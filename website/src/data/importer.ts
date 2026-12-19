import { z } from 'zod'
import * as c from '../contracts/results'
import { decode, ensure, readZip, sha256, strictJson } from './archive'
import { validateStoreReporting } from './reporting'

export const forecastPaths = ['forecasts/area_categories.json', 'forecasts/store_categories.json', 'forecasts/store_products.json']
export const requiredPaths = ['manifest.json', 'experiment_summary.json', 'metric_comparison.json', 'backtest_chart_points.json', 'data_quality_summary.json',
  ...forecastPaths, 'insights/geographic_trends.json', 'insights/seasonal_trends.json', 'insights/customer_recommendations.json', 'demo/stores.json', 'demo/customers.json', 'demo/catalog.json']
export const optionalPaths = ['history/observations.json', 'insights/seasonal_calendar.json', 'feature_ablations.json', 'feature_dictionary.json']
export const v2Paths = ['insights/store_history.json', 'insights/buyer_sales.json', 'insights/forecast_context.json', 'geographic/buyer_areas.geojson']
const allowed = new Set([...requiredPaths, ...optionalPaths, ...v2Paths])
const forbidden = new Set(['transaction_id', 'transaction_item_id', 'customer_id_hash', 'event_datetime', 'raw_json', 'email', 'phone', 'address', 'street_address', 'password'])
function privacy(value: unknown) {
  if (typeof value === 'string') ensure(!/<\s*[a-zA-Z!/]|javascript:|data:text\/html/i.test(value), 'Unsafe HTML/script content in results')
  else if (Array.isArray(value)) value.forEach(privacy)
  else if (value !== null && typeof value === 'object') for (const [key, item] of Object.entries(value)) {
    ensure(!forbidden.has(key), `Private field in website bundle: ${key}`); privacy(item)
  }
}
const key = (...values: unknown[]) => JSON.stringify(values)
const unique = <T>(rows: T[], identity: (r: T) => string, name: string) => {
  const ids = new Set(rows.map(identity)); ensure(ids.size === rows.length, `Duplicate ${name} identity`); return ids
}
const localDay = (time: string) => new Date(Date.parse(time) + 8 * 3600_000).toISOString().slice(0, 10)
const laterDay = (day: string, n: number) => new Date(Date.parse(`${day}T00:00:00Z`) + n * 86400_000).toISOString().slice(0, 10)

export async function importResults(bytes: Uint8Array): Promise<c.ImportedRun> {
  try {
    const files = await readZip(bytes, name => allowed.has(name), allowed.size)
    ensure(requiredPaths.every(p => files.has(p)), 'Missing required result file. Import website_demo_bundle.zip, not source or research ZIPs.')
    const parse = <T>(path: string, schema: z.ZodType<T>, fallback?: T): T => {
      const bytes = files.get(path)
      if (!bytes) { ensure(fallback !== undefined, `Missing ${path}`); return fallback }
      const value = strictJson(bytes); privacy(value)
      const result = schema.safeParse(value)
      ensure(result.success, `Invalid ${path}: ${result.error?.issues.slice(0, 2).map(i => `${i.path.join('.')}: ${i.message}`).join('; ')}`)
      return result.data
    }
    const manifest = parse('manifest.json', c.manifestSchema)
    ensure(manifest.schema_version === '2.0.0' ? [...v2Paths, ...optionalPaths].every(p => files.has(p)) : v2Paths.every(p => !files.has(p)), 'Version-specific reporting payloads missing/unexpected')
    const names = unique(manifest.files, r => r.path, 'declared file')
    ensure(names.size === files.size - 1 && [...files.keys()].every(n => n === 'manifest.json' || names.has(n)), 'Manifest membership mismatch')
    for (const item of manifest.files) {
      const payload = files.get(item.path)
      ensure(payload && payload.length === item.size_bytes, `Missing file or byte count mismatch: ${item.path}`)
      ensure(await sha256(payload) === item.sha256, `Checksum mismatch: ${item.path}`)
    }
    const summary = parse('experiment_summary.json', c.summarySchema)
    const forecastInsights = manifest.schema_version === '2.0.0' ? parse('insights/forecast_context.json', c.forecastInsightsSchema) : { daily_context: [], rankings: [] }
    const run: c.ImportedRun = { manifest, summary,
      stores: parse('demo/stores.json', z.array(c.storeSchema)), customers: parse('demo/customers.json', z.array(c.customerSchema)),
      catalog: parse('demo/catalog.json', c.catalogSchema), forecasts: forecastPaths.flatMap(p => parse(p, z.array(c.forecastSchema))),
      metrics: parse('metric_comparison.json', z.array(c.metricSchema)), backtests: parse('backtest_chart_points.json', z.array(c.backtestSchema)),
      geography: parse('insights/geographic_trends.json', z.array(c.geographySchema)), seasons: parse('insights/seasonal_trends.json', c.seasonsSchema),
      recommendations: parse('insights/customer_recommendations.json', z.array(c.recommendationSchema)), quality: parse('data_quality_summary.json', c.qualitySchema),
      history: parse('history/observations.json', z.array(c.historySchema), []), calendar: parse('insights/seasonal_calendar.json', z.array(c.calendarSchema), []),
      ablations: parse('feature_ablations.json', z.array(c.ablationSchema), []), features: parse('feature_dictionary.json', z.array(c.featureSchema), []),
      archiveSha256: await sha256(bytes),
      storeHistory: manifest.schema_version === '2.0.0' ? parse('insights/store_history.json', c.storeHistorySchema) : null,
      buyerSales: manifest.schema_version === '2.0.0' ? parse('insights/buyer_sales.json', z.array(c.buyerSaleSchema)) : [],
      forecastContext: forecastInsights.daily_context, forecastRankings: forecastInsights.rankings,
      boundaries: manifest.schema_version === '2.0.0' ? parse('geographic/buyer_areas.geojson', c.boundariesSchema) : null,
    }
    const issue = manifest.forecast_issue_date
    ensure(summary.run_id === manifest.run_id && summary.dataset_id === manifest.dataset_id && summary.feature_version === manifest.feature_version, 'Summary identity/version mismatch')
    ensure(localDay(summary.forecast_issue_time) === issue && summary.source_start_date <= summary.source_end_date && summary.source_end_date <= issue, 'Summary source/issue dates mismatch')
    const areas = unique(run.catalog.areas, r => r.area_id, 'area'), categories = unique(run.catalog.categories, r => r.category_id, 'category')
    const stores = unique(run.stores, r => r.store_id, 'store'), customers = unique(run.customers, r => r.customer_id, 'customer')
    const products = unique(run.catalog.products, r => key(r.product_id, r.variant_id), 'product/variant')
    const storeMap = new Map(run.stores.map(r => [r.store_id, r]))
    const productMap = new Map(run.catalog.products.map(r => [key(r.product_id, r.variant_id), r]))
    for (const r of run.stores) ensure(areas.has(r.area_id), 'Unknown store area')
    for (const r of run.customers) ensure(areas.has(r.area_id) && categories.has(r.preferred_category_id), 'Unknown customer preference/area')
    for (const r of run.catalog.products) ensure(categories.has(r.category_id), 'Unknown product category')
    const offerings = new Set<string>()
    for (const r of run.catalog.offerings) {
      ensure(stores.has(r.store_id) && products.has(key(r.product_id, r.variant_id)) && r.effective_from <= (r.effective_until || '9999-12-31'), 'Invalid offering reference/period')
      offerings.add(key(r.store_id, r.product_id, r.variant_id))
    }
    const groupKey = (r: c.ForecastRecord | c.Observation) => key(r.task_scope, r.area_id, r.store_id, r.category_id, r.product_id, r.variant_id)
    const checkScope = (r: c.ForecastRecord | c.Observation) => {
      ensure(areas.has(r.area_id) && categories.has(r.category_id), 'Unknown forecast/history area or category')
      ensure(r.task_scope === 'area_category' ? r.store_id === null : stores.has(r.store_id!) && storeMap.get(r.store_id!)!.area_id === r.area_id, 'Unknown or mismatched store reference')
      if (r.task_scope === 'store_product') {
        const p = productMap.get(key(r.product_id, r.variant_id))
        ensure(p && p.category_id === r.category_id && p.unit_label === r.unit_label && offerings.has(key(r.store_id, r.product_id, r.variant_id)), 'Unknown or mismatched product/variant/unit/offering')
      } else ensure(r.product_id === null && r.variant_id === null, 'Category scope contains product identity')
    }
    unique(run.forecasts, r => key(groupKey(r), r.forecast_date), 'forecast')
    const groups = new Map<string, number>()
    for (let i = 0; i < forecastPaths.length; i++) {
      const rows = parse(forecastPaths[i], z.array(c.forecastSchema))
      ensure(rows.every(r => r.task_scope === ['area_category', 'store_category', 'store_product'][i]), 'Forecast file/scope mismatch')
    }
    for (const r of run.forecasts) {
      checkScope(r)
      ensure(r.run_id === manifest.run_id && Date.parse(r.forecast_issue_time) === Date.parse(summary.forecast_issue_time), 'Forecast run/issue mismatch')
      groups.set(groupKey(r), (groups.get(groupKey(r)) ?? 0) + 1)
    }
    ensure([...groups.values()].every(n => n === 7), 'Incomplete seven-day forecast group')
    ensure(run.forecasts.filter(r => r.forecast_status === 'publishable').length === summary.published_rows && run.forecasts.filter(r => r.forecast_status === 'withheld').length === summary.withheld_rows, 'Forecast summary counts mismatch')
    ensure(stores.size === summary.stores && areas.size === summary.areas && products.size === summary.products && categories.size === summary.category_count, 'Dictionary summary counts mismatch')
    unique(run.metrics, r => key(r.task_scope, r.stage, r.method, r.ablation, r.metric_name), 'metric')
    const populations = new Map<string, string>(), metricGroups = new Map<string, number>()
    for (const r of run.metrics) {
      ensure(r.run_id === manifest.run_id && r.dataset_id === manifest.dataset_id && r.window_end <= issue, 'Metric identity/window mismatch')
      const p = key(r.task_scope, r.stage), v = key(r.rows, r.groups, r.folds, r.scored_key_sha256, r.window_start, r.window_end)
      ensure(!populations.has(p) || populations.get(p) === v, 'Metric comparison scored populations differ')
      populations.set(p, v)
      const g = key(p, r.method, r.ablation); metricGroups.set(g, (metricGroups.get(g) ?? 0) + 1)
    }
    ensure([...metricGroups.values()].every(n => n === 4), 'Incomplete metric set')
    for (const scope of ['area_category', 'store_category', 'store_product'] as c.Scope[]) {
      const selected = summary.selected_models[scope]
      const measured = run.metrics.find(r => r.task_scope === scope && r.stage === 'validation' && r.metric_name === 'MAE' && r.method === selected.method && r.ablation === selected.ablation)
      ensure(measured && measured.value === selected.validation_MAE && measured.scored_key_sha256 === selected.scored_key_sha256, 'Selected model does not match validation evidence')
    }
    unique(run.backtests, r => key(r.task_scope, r.stage, r.method, r.ablation, r.issue_time, r.forecast_date), 'backtest')
    for (const r of run.backtests) ensure(r.run_id === manifest.run_id && r.forecast_date === laterDay(localDay(r.issue_time), r.horizon_day) && r.forecast_date <= issue && r.groups <= r.rows, 'Backtest identity/horizon mismatch')
    unique(run.recommendations, r => key(r.customer_id, r.rank), 'recommendation rank')
    for (const r of run.recommendations) ensure(customers.has(r.customer_id) && offerings.has(key(r.store_id, r.product_id, r.variant_id)), 'Unknown recommendation identity/offering')
    unique(run.history, r => key(groupKey(r), r.date), 'historical observation')
    for (const r of run.history) {
      checkScope(r)
      ensure(r.date <= issue && r.date >= laterDay(issue, 1 - summary.history_days_exported) && r.observed_members <= r.expected_members, 'Historical date/coverage mismatch')
      const observed = ['observed', 'observed_zero'].includes(r.observation_status)
      ensure(observed === (r.actual_units !== null), 'Missing or censored history must remain null')
    }
    unique(run.geography, r => key(r.area_id, r.category_id), 'geographic trend')
    for (const r of run.geography) {
      ensure(areas.has(r.area_id) && categories.has(r.category_id) && r.as_of <= issue && r.observed_days_7 <= r.expected_days, 'Invalid geographic identity/coverage')
      ensure(r.status !== 'complete' || r.recent_units !== null && r.prior_units !== null && r.observed_days_7 === 7, 'Complete geographic trend lacks observed data')
      const pct = r.recent_units !== null && r.prior_units ? 100 * (r.recent_units - r.prior_units) / r.prior_units : null
      ensure(pct === null ? r.change_pct === null : r.change_pct !== null && Math.abs(pct - r.change_pct) < 1e-9, 'Geographic change percentage mismatch')
    }
    for (const flags of Object.values(summary.training_calendar_coverage ?? {}))
      for (const counts of Object.values(flags ?? {})) ensure(counts.positive_rows <= counts.known_rows, 'Invalid seasonal training coverage')
    for (const r of run.seasons.historical_sales) ensure(categories.has(r.category_id) && r.observed_rows <= r.rows && r.dates <= r.rows, 'Invalid seasonal reference/count')
    unique(run.calendar, r => r.event_id, 'calendar event')
    for (const r of run.calendar) ensure(r.date_start <= r.date_end && Date.parse(r.known_at) <= Date.parse(summary.forecast_issue_time) &&
      (r.geographic_scope === 'global' || r.geographic_scope === 'area' && areas.has(r.scope_id) || r.geographic_scope === 'store' && stores.has(r.scope_id)), 'Invalid calendar reference/knowledge/period')
    for (const r of run.ablations) ensure(run.metrics.some(m => m.task_scope === r.task_scope && m.stage === 'validation' && m.method === r.method && m.ablation === r.ablation && m.metric_name === 'MAE' && m.value === r.MAE && m.scored_key_sha256 === r.scored_key_sha256), 'Ablation differs from measured validation')
    if (manifest.schema_version === '2.0.0') await validateStoreReporting(run)
    return run
  } catch (error) {
    throw new Error(`Result import rejected: ${error instanceof Error ? error.message : String(error)}`)
  }
}

export interface SourcePreview { file: string; columns: string[]; rows: number; preview: string[][] }
export function inspectCsv(bytes: Uint8Array, filename: string): SourcePreview {
  ensure(bytes.length <= 16 * 1024 ** 2, 'CSV preview limit is 16 MiB per file')
  const text = decode(bytes).replace(/^\uFEFF/, '')
  const rows: string[][] = []
  let field = '', row: string[] = [], quoted = false, count = 0
  const finish = () => { row.push(field); field = ''; if (row.some(v => v !== '')) { if (rows.length < 6) rows.push(row); count++ }; row = [] }
  for (let i = 0; i < text.length; i++) {
    const c = text[i]
    if (c === '"') { if (quoted && text[i + 1] === '"') { field += '"'; i++ } else quoted = !quoted }
    else if (!quoted && c === ',') { row.push(field); field = '' }
    else if (!quoted && (c === '\n' || c === '\r')) { if (c === '\r' && text[i + 1] === '\n') i++; finish() }
    else { if (field.length < 500) field += c }
    ensure(row.length < 200, 'Too many CSV columns')
  }
  ensure(!quoted, 'Unclosed CSV quoted field')
  if (field || row.length) finish()
  ensure(rows.length > 0, 'Empty CSV')
  ensure(rows[0].every(name => name.trim().length > 0) && new Set(rows[0]).size === rows[0].length, 'CSV headers must be nonempty and unique')
  return { file: filename, columns: rows[0], rows: Math.max(0, count - 1), preview: rows.slice(1) }
}
export async function inspectSource(bytes: Uint8Array, filename: string): Promise<SourcePreview[]> {
  if (filename.toLowerCase().endsWith('.csv')) return [inspectCsv(bytes, filename)]
  const tables = new Set(['areas', 'categories', 'coverage', 'customers_demo', 'inventory_daily', 'order_buyer_areas', 'product_offerings', 'products', 'promotions', 'seasonal_events', 'stores', 'transactions', 'user_events'].map(n => `${n}.csv`))
  const files = await readZip(bytes, n => tables.has(n) || ['dataset_manifest.json', 'generation_report.json'].includes(n), 15, 64 * 1024 ** 2)
  ensure(files.has('dataset_manifest.json'), 'Expected a canonical input ZIP with dataset_manifest.json')
  const manifest = strictJson(files.get('dataset_manifest.json')!) as Record<string, unknown>
  ensure(manifest.schema_version === 'bale-ml-input-v2', 'Unsupported raw source schema')
  return [...files].filter(([n]) => n.endsWith('.csv')).map(([n, b]) => inspectCsv(b, n))
}

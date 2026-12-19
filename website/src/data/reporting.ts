import type { BuyerSale, DailySale, ForecastRecord, ImportedRun, SeasonalSale } from '../contracts/results'
import { ensure, sha256 } from './archive'

const key = (...parts: unknown[]) => JSON.stringify(parts)
export const itemKey = (r: { store_id: string; task_scope: string; category_id: string | null; product_id: string | null; variant_id: string | null }) => key(r.store_id, r.task_scope, r.category_id, r.product_id, r.variant_id)
const observed = (r: DailySale) => ['observed', 'observed_zero'].includes(r.observation_status)
const days = (start: string, end: string) => Math.round((Date.parse(end) - Date.parse(start)) / 86400_000) + 1
const close = (a: number, b: number) => Math.abs(a - b) <= 1e-8 * Math.max(1, Math.abs(a), Math.abs(b))
function unique<T>(rows: T[], identity: (r: T) => string) { ensure(new Set(rows.map(identity)).size === rows.length, 'Duplicate store reporting identity') }

export function historicalRankings(rows: DailySale[], start: string, end: string) {
  const groups = new Map<string, DailySale[]>()
  for (const r of rows) if (r.date >= start && r.date <= end) {
    const id = itemKey(r), members = groups.get(id) ?? []; members.push(r); groups.set(id, members)
  }
  return [...groups.values()].map(rs => ({ ...rs[0], recorded_units: rs.reduce((n, r) => n + r.recorded_units, 0),
    expected_days: days(start, end), available_days: rs.length, complete_days: rs.filter(observed).length,
    period_complete: rs.filter(observed).length === days(start, end),
    limitation_codes: [...new Set(rs.filter(r => !observed(r)).map(r => r.observation_status))].join('; ') || (rs.length === days(start, end) ? '' : 'outside_source_period'),
  })).sort((a, b) => b.recorded_units - a.recorded_units || itemKey(a).localeCompare(itemKey(b)))
}

export function buyerRankings(rows: BuyerSale[]) {
  const groups = new Map<string | null, BuyerSale[]>()
  for (const r of rows) { const members = groups.get(r.buyer_area_id) ?? []; members.push(r); groups.set(r.buyer_area_id, members) }
  return [...groups].map(([buyer_area_id, rs]) => ({ buyer_area_id, recorded_units: rs.reduce((n, r) => n + r.recorded_units, 0), completed_orders: rs.reduce((n, r) => n + r.completed_orders, 0) }))
    .sort((a, b) => b.recorded_units - a.recorded_units)
}

/** Only a full seven-date group can receive an upcoming-seven-day total. */
export function forecastRankings(rows: ForecastRecord[], scope: 'store_product' | 'store_category') {
  const groups = new Map<string, ForecastRecord[]>()
  for (const r of rows.filter(r => r.task_scope === scope)) {
    const id = key(r.store_id, r.category_id, r.product_id, r.variant_id), members = groups.get(id) ?? []; members.push(r); groups.set(id, members)
  }
  return [...groups.values()].map(rs => ({ ...rs[0], dates: rs.length, published_dates: rs.filter(r => r.forecast_status === 'publishable').length,
    predicted_units: rs.length === 7 && rs.every(r => r.forecast_status === 'publishable' && r.predicted_units !== null) ? rs.reduce((n, r) => n + r.predicted_units!, 0) : null,
    limitation_codes: [...new Set(rs.flatMap(r => r.limitation_codes))],
  })).sort((a, b) => (b.predicted_units ?? -1) - (a.predicted_units ?? -1) || String(a.variant_id ?? a.category_id).localeCompare(String(b.variant_id ?? b.category_id)))
}

export async function validateStoreReporting(run: ImportedRun) {
  const h = run.storeHistory!, areas = new Map(run.catalog.areas.map(r => [r.area_id, r])), stores = new Map(run.stores.map(r => [r.store_id, r]))
  const categories = new Set(run.catalog.categories.map(r => r.category_id)), products = new Map(run.catalog.products.map(r => [key(r.product_id, r.variant_id), r]))
  ensure(h.source_start_date === run.summary.source_start_date && h.source_end_date === run.summary.source_end_date, 'Reporting source period mismatch')
  const check = (r: DailySale | BuyerSale) => {
    ensure(stores.has(r.store_id) && r.date >= h.source_start_date && r.date <= h.source_end_date, 'Invalid reporting store/date')
    if (r.task_scope === 'all') ensure(r.category_id === null && r.product_id === null && r.variant_id === null, 'All-store row carries item identity')
    else {
      ensure(categories.has(r.category_id!), 'Invalid reporting category')
      if (r.task_scope === 'store_product') {
        const p = products.get(key(r.product_id, r.variant_id))
        ensure(p && p.category_id === r.category_id && (!('unit_label' in r) || p.unit_label === r.unit_label), 'Invalid reporting product/unit')
      } else ensure(r.product_id === null && r.variant_id === null && (!('unit_label' in r) || r.unit_label === 'sellable_item_units'), 'Invalid category reporting identity/unit')
    }
  }
  unique(h.daily_sales, r => key(itemKey(r), r.date))
  const dailyGroups = new Map<string, DailySale[]>(), totals = new Map<string, number[]>()
  for (const r of h.daily_sales) {
    check(r)
    ensure(r.observation_status !== 'observed_zero' || r.recorded_units === 0, 'Observed zero carries sales')
    const members = dailyGroups.get(itemKey(r)) ?? []; members.push(r); dailyGroups.set(itemKey(r), members)
    const id = key(r.store_id, r.category_id, r.date), v = totals.get(id) ?? [0, 0]
    v[r.task_scope === 'store_product' ? 1 : 0] += r.recorded_units; totals.set(id, v)
  }
  ensure([...dailyGroups.values()].every(rs => rs.length === days(h.source_start_date, h.source_end_date)), 'Truncated daily reporting series')
  ensure([...totals.values()].every(v => close(v[0], v[1])), 'Historical category/product totals differ')
  const events = new Map(run.calendar.map(r => [r.event_id, r]))
  const matches = (e: ImportedRun['calendar'][number], store: string) => e.is_active === 'true' && (e.geographic_scope === 'global' || e.geographic_scope === 'store' && e.scope_id === store || e.geographic_scope === 'area' && e.scope_id === stores.get(store)?.area_id)
  unique(h.seasonal_sales, r => key(itemKey(r), r.event_id))
  const seasonKeys = new Set(h.seasonal_sales.map(r => key(itemKey(r), r.event_id)))
  const assortment = (r: SeasonalSale) => {
    const counts = new Map<string, number>()
    for (const rs of dailyGroups.values()) if (rs[0].store_id === r.store_id && rs[0].category_id === r.category_id && rs[0].task_scope === 'store_product') {
      const n = rs.filter(d => d.date >= r.period_start && d.date <= r.period_end && !['not_offered', 'not_started', 'ended', 'offering_unknown'].includes(d.observation_status)).length
      if (n) counts.set(key(rs[0].product_id, rs[0].variant_id), n)
    }
    return JSON.stringify([...counts].sort((a, b) => a[0].localeCompare(b[0])))
  }
  for (const r of h.seasonal_sales) {
    const e = events.get(r.event_id), rs = dailyGroups.get(itemKey(r))?.filter(d => d.date >= r.period_start && d.date <= r.period_end) ?? []
    ensure(e && matches(e, r.store_id) && e.date_start === r.period_start && e.date_end === r.period_end && e.event_type === r.event_type && e.event_name === r.event_name && r.year === Number(e.date_start.slice(0, 4)), 'Invalid seasonal occurrence')
    ensure(rs.length > 0 && r.available_days === rs.length && r.expected_days === days(r.period_start, r.period_end) && r.complete_days === rs.filter(observed).length && r.period_complete === (r.complete_days === r.expected_days) && close(r.recorded_units, rs.reduce((n, d) => n + d.recorded_units, 0)), 'Seasonal totals/coverage differ from daily history')
    const prior = h.seasonal_sales.find(p => itemKey(p) === itemKey(r) && p.year === r.year - 1 && p.event_type === r.event_type && p.event_name === r.event_name && events.get(p.event_id)?.geographic_scope === e.geographic_scope && events.get(p.event_id)?.scope_id === e.scope_id)
    const comparable = prior && prior.period_complete && r.period_complete && prior.expected_days === r.expected_days && prior.recorded_units > 0 && (r.task_scope !== 'store_category' || assortment(r) === assortment(prior))
    ensure(comparable ? r.comparison_event_id === prior.event_id && r.growth_pct !== null && close(r.growth_pct, 100 * (r.recorded_units - prior.recorded_units) / prior.recorded_units) : r.comparison_event_id === null && r.growth_pct === null, 'Invalid historical growth comparison')
  }
  for (const [id, rs] of dailyGroups) for (const e of run.calendar) if (matches(e, rs[0].store_id) && rs.some(r => r.date >= e.date_start && r.date <= e.date_end)) ensure(seasonKeys.has(key(id, e.event_id)), 'Missing seasonal reporting group')
  unique(run.buyerSales, r => key(itemKey(r), r.date, r.buyer_area_id))
  const buyer = new Map<string, number>(), geoTotals = new Map<string, number[]>()
  for (const r of run.buyerSales) {
    check(r); ensure((r.buyer_area_id === null || areas.has(r.buyer_area_id)) && r.recorded_units > 0, 'Invalid buyer area/quantity')
    const id = key(r.store_id, r.date, r.buyer_area_id), v = geoTotals.get(id) ?? [0, 0, 0]
    v[r.task_scope === 'all' ? 0 : r.task_scope === 'store_category' ? 1 : 2] += r.recorded_units; geoTotals.set(id, v)
    if (r.task_scope !== 'all') { const k = key(itemKey(r), r.date); buyer.set(k, (buyer.get(k) ?? 0) + r.recorded_units) }
  }
  ensure([...geoTotals.values()].every(v => close(v[0], v[1]) && close(v[1], v[2])), 'Buyer geographic scopes differ')
  for (const r of h.daily_sales) { const k = key(itemKey(r), r.date); ensure(close(buyer.get(k) ?? 0, r.recorded_units), 'Known/unknown buyer totals differ from history'); buyer.delete(k) }
  ensure(!buyer.size, 'Buyer sales lack historical series')
  unique(run.forecastContext, r => key(r.task_scope, r.store_id, r.area_id, r.category_id, r.product_id, r.variant_id, r.forecast_date))
  ensure(run.forecastContext.length === run.forecasts.length, 'Incomplete forecast context')
  const ctx = new Map(run.forecastContext.map(r => [key(r.task_scope, r.store_id, r.area_id, r.category_id, r.product_id, r.variant_id, r.forecast_date), r]))
  for (const r of run.forecasts) {
    const c = ctx.get(key(r.task_scope, r.store_id, r.area_id, r.category_id, r.product_id, r.variant_id, r.forecast_date)), choice = run.summary.selected_models[r.task_scope]
    ensure(['lightgbm', 'xgboost', 'random_forest'].includes(choice.method) && r.method === choice.method && r.ablation === choice.ablation, 'V2 publication requires selected trained ML model')
    const expected = run.calendar.filter(e => e.is_active === 'true' && e.date_start <= r.forecast_date && e.date_end >= r.forecast_date && (e.geographic_scope === 'global' || e.geographic_scope === 'store' && e.scope_id === r.store_id || e.geographic_scope === 'area' && e.scope_id === r.area_id)).map(e => e.event_id)
    ensure(c && c.seasonal_features_used === ['A1', 'A2', 'A3'].includes(choice.ablation) && JSON.stringify(c.event_ids) === JSON.stringify(expected), 'Forecast event context mismatch')
  }
  for (const [scope, choice] of Object.entries(run.summary.selected_models)) {
    const eligible = run.metrics.filter(m => m.task_scope === scope && m.stage === 'validation' && m.metric_name === 'MAE' && ['lightgbm', 'xgboost', 'random_forest'].includes(m.method))
    ensure(eligible.length > 0 && choice.validation_MAE === Math.min(...eligible.map(m => m.value!)), 'Published model is not best validation ML candidate')
  }
  unique(run.forecastRankings, itemKey)
  const expectedRankings = ['store_product', 'store_category'].flatMap(scope => forecastRankings(run.forecasts, scope as 'store_product' | 'store_category'))
  ensure(expectedRankings.length === run.forecastRankings.length, 'Incomplete forecast rankings')
  for (const row of run.forecastRankings) {
    const expected = expectedRankings.find(r => itemKey({ ...r, store_id: r.store_id! }) === itemKey(row))
    ensure(expected && expected.unit_label === row.unit_label && expected.published_dates === row.published_days && (expected.predicted_units === null ? row.seven_day_units === null && row.rank === null : row.seven_day_units !== null && close(expected.predicted_units, row.seven_day_units)), 'Seven-day ranking differs from imported predictions')
  }
  for (const store of run.stores) for (const scope of ['store_category', 'store_product']) {
    const ranked = run.forecastRankings.filter(r => r.store_id === store.store_id && r.task_scope === scope && r.seven_day_units !== null).sort((a, b) => b.seven_day_units! - a.seven_day_units! || a.category_id.localeCompare(b.category_id) || (a.variant_id ?? '').localeCompare(b.variant_id ?? ''))
    ensure(ranked.every((r, i) => r.rank === i + 1), 'Invalid forecast ranking order')
  }
  unique(run.boundaries!.features, f => f.properties.psgc_code)
  const mapped = run.boundaries!.features.filter(f => f.properties.area_id !== null)
  unique(mapped, f => f.properties.area_id!)
  for (const f of mapped) ensure(areas.get(f.properties.area_id!)?.psgc_code === f.properties.psgc_code, 'Boundary/PSGC mapping mismatch')
  for (const f of run.boundaries!.features) {
    const rings = f.geometry.type === 'Polygon' ? f.geometry.coordinates : f.geometry.coordinates.flat()
    ensure(rings.every(r => JSON.stringify(r[0]) === JSON.stringify(r.at(-1))), 'Unclosed geographic polygon')
  }
  // Canonical geometry fingerprint excludes input-dependent area IDs. Fixed eight
  // decimal coordinates verify the pinned public source without external fetches.
  const coordinates = (v: unknown): string => Array.isArray(v) ? '[' + v.map(coordinates).join(',') + ']' : (v as number).toFixed(8)
  const fingerprint = run.boundaries!.features.map(f => `${f.properties.psgc_code}|${f.properties.barangay}|${f.geometry.type}|${coordinates(f.geometry.coordinates)}`).join('\n')
  ensure(await sha256(new TextEncoder().encode(fingerprint)) === 'c812c50540f48fe919fdeba05976f3e0270030549ce740041915a9a487635266', 'Boundary geometry differs from pinned public source')
}

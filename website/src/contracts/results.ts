/** Version 1 result records; archive and relational checks live in data/importer. */
import { z } from 'zod'

export const scopeSchema = z.enum(['area_category', 'store_category', 'store_product'])
export const id = z.string().regex(/^[A-Za-z0-9][A-Za-z0-9_.:-]{0,99}$/).refine(v => !['constructor', 'prototype', '__proto__'].includes(v))
export const day = z.iso.date()
export const instant = z.iso.datetime({ offset: true })
export const nonnegative = z.number().finite().nonnegative()
export const count = z.number().int().positive()
export const forecastSchema = z.strictObject({
  run_id: id, task_scope: scopeSchema, store_id: id.nullable(), area_id: id,
  category_id: id, product_id: id.nullable(), variant_id: id.nullable(),
  forecast_issue_time: instant, forecast_date: day, horizon_day: z.number().int().min(1).max(7),
  predicted_units: nonnegative.nullable(), unit_label: z.string().min(1), method: z.string().min(1),
  ablation: z.string().min(1), model_version: z.string().min(1),
  forecast_status: z.enum(['publishable', 'withheld']), coverage_status: z.string().min(1),
  limitation_codes: z.array(z.string().min(1)),
}).superRefine((row, ctx) => {
  if ((row.forecast_status === 'publishable') !== (row.predicted_units !== null))
    ctx.addIssue({ code: 'custom', message: 'Forecast status/value mismatch' })
  if (row.forecast_status === 'withheld' && !row.limitation_codes.length)
    ctx.addIssue({ code: 'custom', message: 'Withheld forecast requires a reason' })
  if ((row.task_scope === 'area_category') !== (row.store_id === null))
    ctx.addIssue({ code: 'custom', message: 'Scope/store mismatch' })
  if (row.task_scope === 'store_product' ? row.product_id === null || row.variant_id === null : row.product_id !== null || row.variant_id !== null)
    ctx.addIssue({ code: 'custom', message: 'Scope/product mismatch' })
  const localIssueDay = new Date(new Date(row.forecast_issue_time).getTime() + 8 * 3600_000).toISOString().slice(0, 10)
  const target = new Date(`${localIssueDay}T00:00:00Z`)
  target.setUTCDate(target.getUTCDate() + row.horizon_day)
  if (target.toISOString().slice(0, 10) !== row.forecast_date)
    ctx.addIssue({ code: 'custom', message: 'Forecast horizon/date mismatch' })
})
export const metricSchema = z.strictObject({
  run_id: id, dataset_id: id, task_scope: scopeSchema, stage: z.enum(['validation', 'test']),
  method: z.string().min(1), ablation: z.string().min(1), metric_name: z.enum(['MAE', 'RMSE', 'bias', 'WAPE']),
  value: z.number().finite().nullable(), rows: count, groups: count, folds: count,
  scored_key_sha256: z.string().regex(/^[a-f0-9]{64}$/), window_start: day, window_end: day,
}).superRefine((row, ctx) => {
  if (row.value === null ? row.metric_name !== 'WAPE' : row.metric_name !== 'bias' && row.value < 0)
    ctx.addIssue({ code: 'custom', message: 'Invalid metric value' })
  if (row.window_end < row.window_start)
    ctx.addIssue({ code: 'custom', message: 'Invalid metric window' })
})
export type ForecastRecord = z.infer<typeof forecastSchema>
export type MetricRecord = z.infer<typeof metricSchema>

export const NOTICE = 'Synthetic / Simulated Data — Not Actual Store Sales'
const text = z.string().min(1).max(2000)
const label = z.string().min(1).max(200).refine(v => !/[<>@\x00-\x1f]|https?:\/\/|\b(demo|fake|mock|sample|test|synthetic)\b|\d{7,}/i.test(v), 'Unsafe/private/artificial display label')
const hash = z.string().regex(/^[a-f0-9]{64}$/)
const zeroCount = z.number().int().nonnegative()
const strings = z.array(text)
const numerical = z.number().finite()
export const manifestSchema = z.strictObject({
  schema_version: z.enum(['1.0.0', '2.0.0']), bundle_type: z.literal('bale_ml_website_results'),
  run_id: id, dataset_id: id, data_kind: z.literal('synthetic'), notice: z.literal(NOTICE),
  export_visibility: z.literal('synthetic_demo_only'), generated_at_utc: instant,
  timezone: z.literal('Asia/Manila'), forecast_target: z.literal('completed_sale_units_v2'),
  forecast_issue_date: day, horizon_days: z.literal(7), geography_basis: z.literal('store_origin'),
  source_revision: z.string().nullable(), source_working_tree_dirty: z.boolean().nullable(),
  package_code_sha256: hash.nullable(), feature_version: text,
  files: z.array(z.strictObject({ path: text, sha256: hash, size_bytes: zeroCount })).max(21),
})
const choice = z.strictObject({ method: text, ablation: text, scored_key_sha256: hash,
  selection_basis: z.literal('validation_MAE_only'), validation_MAE: nonnegative })
const calendarCoverage = z.partialRecord(scopeSchema, z.record(z.string().regex(/^is_[a-z0-9_]{1,80}$/), z.strictObject({ known_rows: zeroCount, positive_rows: zeroCount }))).nullable()
export const summarySchema = z.strictObject({
  run_id: id, dataset_id: id, data_kind: z.literal('synthetic'), notice: z.literal(NOTICE),
  forecast_target: z.literal('completed_sale_units_v2'), feature_version: text, generated_at_utc: instant,
  forecast_issue_time: instant, horizon_days: z.literal(7), geography_basis: z.literal('store_origin'), approach: text,
  settings: z.strictObject({ max_training_origins: count, minimum_history_days: count, origin_stride_days: count, threads: count, trees: count, validation_folds: count }),
  schedule: z.strictObject({ final_issue: day, test_end: day, test_issue: day, test_start: day, training_origins: z.array(day), validation_issues: z.array(day) }),
  selected_models: z.record(scopeSchema, choice), best_validation_baselines: z.record(scopeSchema, choice),
  test_used_for_selection: z.literal(false), selection_sha256: hash,
  ablations: z.record(scopeSchema, strings), skipped_ablations: z.record(scopeSchema, strings),
  published_rows: zeroCount, withheld_rows: zeroCount, limitations: strings,
  dependency_versions: z.partialRecord(z.enum(['lightgbm', 'numpy', 'pandas', 'scikit-learn', 'xgboost', 'matplotlib']), text), random_seed: zeroCount.optional(),
  training_calendar_coverage: calendarCoverage.optional(), source_start_date: day, source_end_date: day,
  history_days_exported: z.number().int().min(1).max(90), stores: zeroCount, areas: zeroCount,
  products: zeroCount, category_count: zeroCount, totals_policy: z.literal('independently_estimated'),
})
export const storeSchema = z.strictObject({ store_id: id, store_name: label, area_id: id, active_from: day, active_status: z.enum(['active', 'inactive']) })
export const customerSchema = z.strictObject({ customer_id: id, display_name: label, area_id: id, preferred_category_id: id })
export const catalogSchema = z.strictObject({
  areas: z.array(z.strictObject({ area_id: id, city: label, barangay: label, psgc_code: z.string().regex(/^\d{10}$/).nullable().optional() })),
  categories: z.array(z.strictObject({ category_id: id, category_name: label })),
  products: z.array(z.strictObject({ product_id: id, variant_id: id, category_id: id, product_name: label, variant_name: label, unit_label: label })),
  offerings: z.array(z.strictObject({ store_id: id, product_id: id, variant_id: id, effective_from: day, effective_until: day.nullable().or(z.literal('')), status: z.enum(['active', 'inactive', 'discontinued']) })),
})
export const backtestSchema = z.strictObject({ run_id: id, task_scope: scopeSchema, stage: z.enum(['validation', 'test']), method: text, ablation: text,
  issue_time: instant, forecast_date: day, horizon_day: z.number().int().min(1).max(7), actual_units_sum: nonnegative, predicted_units_sum: nonnegative,
  MAE: nonnegative, rows: count, groups: count })
export const geographySchema = z.strictObject({ area_id: id, category_id: id, geography_basis: z.literal('store_origin'), as_of: day,
  recent_units: nonnegative.nullable(), prior_units: nonnegative.nullable(), change_pct: numerical.nullable(),
  observed_days_7: z.number().int().min(0).max(7), expected_days: z.literal(7), participating_stores: count, status: z.enum(['complete', 'insufficient_coverage']) })
export const seasonSchema = z.strictObject({ category_id: id, event_type: text, task_scope: z.literal('area_category'), geography_basis: z.literal('store_origin'),
  rows: count, observed_rows: zeroCount, dates: count, mean_units: nonnegative.nullable(), total_units: nonnegative.nullable(), interpretation: z.literal('descriptive_configured_period_not_causal_uplift') })
export const seasonsSchema = z.strictObject({ historical_sales: z.array(seasonSchema), limitations: strings, training_calendar_coverage: calendarCoverage })
export const recommendationSchema = z.strictObject({ customer_id: id, store_id: id, product_id: id, variant_id: id, rank: count, reason_codes: strings.min(1),
  availability_status: z.enum(['unknown', 'available', 'stockout']), source: z.literal('rule_based_synthetic_preferences') })
export const historySchema = z.strictObject({ task_scope: scopeSchema, store_id: id.nullable(), area_id: id, category_id: id, product_id: id.nullable(), variant_id: id.nullable(),
  date: day, actual_units: nonnegative.nullable(), observation_status: z.enum(['observed', 'observed_zero', 'incomplete_group', 'quarantined_source', 'not_started', 'ended', 'missing_report', 'closed', 'operating_unknown', 'stockout', 'partial_report', 'unknown_report', 'availability_unknown', 'not_offered', 'offering_unknown']), unit_label: text, cohort_id: text, expected_members: count, observed_members: zeroCount })
export const calendarSchema = z.strictObject({ event_id: id, event_name: label, event_type: text, date_start: day, date_end: day,
  geographic_scope: z.enum(['global', 'area', 'store']), scope_id: z.string(), known_at: instant, is_active: z.enum(['true', 'false']) })
export const ablationSchema = z.strictObject({ task_scope: scopeSchema, method: text, ablation: text, MAE: nonnegative,
  delta_MAE_vs_A0: numerical.nullable(), improvement_pct_vs_A0: numerical.nullable(), rows: count, scored_key_sha256: hash })
export const featureSchema = z.strictObject({ name: text, family: text, description: text, knowledge_rule: text, missing_policy: text, version: text })
export const qualitySchema = z.strictObject({ behavior_available: z.boolean(), blocked_observations: zeroCount, global_block: z.boolean(), limitations: strings,
  source_timezone_for_naive: z.string().nullable(), static_metadata_tables: strings,
  tables: z.partialRecord(z.enum(['areas.csv', 'categories.csv', 'coverage.csv', 'customers_demo.csv', 'inventory_daily.csv', 'order_buyer_areas.csv', 'product_offerings.csv', 'products.csv', 'promotions.csv', 'seasonal_events.csv', 'stores.csv', 'transactions.csv', 'user_events.csv']), z.strictObject({ accepted_rows: zeroCount, duplicate_rows_removed: zeroCount, excluded_rows: zeroCount,
    input_rows: zeroCount, quarantined_rows: zeroCount, visible_rows: zeroCount.optional(), not_processed_rows: zeroCount.optional() })) })

export type Scope = z.infer<typeof scopeSchema>
export type Manifest = z.infer<typeof manifestSchema>
export type Summary = z.infer<typeof summarySchema>
export type Store = z.infer<typeof storeSchema>
export type Customer = z.infer<typeof customerSchema>
export type Catalog = z.infer<typeof catalogSchema>
export type Backtest = z.infer<typeof backtestSchema>
export type Geography = z.infer<typeof geographySchema>
export type Seasons = z.infer<typeof seasonsSchema>
export type Recommendation = z.infer<typeof recommendationSchema>
export type Observation = z.infer<typeof historySchema>
export type CalendarEvent = z.infer<typeof calendarSchema>
export type Ablation = z.infer<typeof ablationSchema>
export type Feature = z.infer<typeof featureSchema>
export type Quality = z.infer<typeof qualitySchema>
const storeScope = z.enum(['store_product', 'store_category'])
const itemIdentity = { store_id: id, task_scope: storeScope, category_id: id, product_id: id.nullable(), variant_id: id.nullable() }
export const dailySaleSchema = z.strictObject({ ...itemIdentity, date: day, recorded_units: nonnegative, observation_status: historySchema.shape.observation_status, unit_label: text })
export const seasonalSaleSchema = z.strictObject({ ...itemIdentity, recorded_units: nonnegative, unit_label: text, period_start: day, period_end: day,
  expected_days: count, available_days: zeroCount, complete_days: zeroCount, period_complete: z.boolean(), limitation_codes: strings,
  event_id: id, event_type: text, event_name: label, year: z.number().int(), growth_pct: numerical.nullable(), comparison_event_id: id.nullable() })
export const storeHistorySchema = z.strictObject({ source_start_date: day, source_end_date: day, daily_sales: z.array(dailySaleSchema), seasonal_sales: z.array(seasonalSaleSchema),
  selection_policy: z.literal('trained_models_validation_MAE'), limitations: strings })
export const buyerSaleSchema = z.strictObject({ ...itemIdentity, task_scope: z.enum(['all', 'store_product', 'store_category']), category_id: id.nullable(),
  date: day, recorded_units: nonnegative, buyer_area_id: id.nullable(), completed_orders: count })
export const forecastContextSchema = z.strictObject({ task_scope: scopeSchema, store_id: id.nullable(), area_id: id, category_id: id, product_id: id.nullable(), variant_id: id.nullable(),
  forecast_date: day, seasonal_features_used: z.boolean(), event_ids: z.array(id) })
export const forecastRankingSchema = z.strictObject({ ...itemIdentity, seven_day_units: nonnegative.nullable(), unit_label: text, published_days: z.number().int().min(0).max(7), rank: count.nullable() })
export const forecastInsightsSchema = z.strictObject({ daily_context: z.array(forecastContextSchema), rankings: z.array(forecastRankingSchema) })
const position = z.tuple([z.number().finite().min(120).max(130), z.number().finite().min(4).max(22)])
const ring = z.array(position).min(4)
export const boundariesSchema = z.strictObject({ type: z.literal('FeatureCollection'),
  source_url: z.literal('https://github.com/faeldon/philippines-json-maps/tree/c723de5be61a2445cb1494d4f8c00ec211a30601'),
  source_sha256: z.literal('4deb3dc5c5c613f5dbaf747fab314a6d20c18610db205b8a8caf0a0cc6ad510c'),
  attribution: text, crs_name: z.literal('EPSG:4326'), features: z.array(z.strictObject({ type: z.literal('Feature'),
    properties: z.strictObject({ psgc_code: z.string().regex(/^1102315\d{3}$/), barangay: label, area_id: id.nullable() }),
    geometry: z.discriminatedUnion('type', [z.strictObject({ type: z.literal('Polygon'), coordinates: z.array(ring).min(1) }),
      z.strictObject({ type: z.literal('MultiPolygon'), coordinates: z.array(z.array(ring).min(1)).min(1) })]) })).length(40) })
export type DailySale = z.infer<typeof dailySaleSchema>
export type SeasonalSale = z.infer<typeof seasonalSaleSchema>
export type StoreHistory = z.infer<typeof storeHistorySchema>
export type BuyerSale = z.infer<typeof buyerSaleSchema>
export type ForecastContext = z.infer<typeof forecastContextSchema>
export type ForecastRanking = z.infer<typeof forecastRankingSchema>
export type Boundaries = z.infer<typeof boundariesSchema>
export interface ImportedRun {
  manifest: Manifest; summary: Summary; stores: Store[]; customers: Customer[]; catalog: Catalog;
  forecasts: ForecastRecord[]; metrics: MetricRecord[]; backtests: Backtest[]; geography: Geography[];
  seasons: Seasons; recommendations: Recommendation[]; history: Observation[]; calendar: CalendarEvent[];
  ablations: Ablation[]; features: Feature[]; quality: Quality; archiveSha256: string;
  storeHistory: StoreHistory | null; buyerSales: BuyerSale[]; forecastContext: ForecastContext[]; forecastRankings: ForecastRanking[]; boundaries: Boundaries | null;
}

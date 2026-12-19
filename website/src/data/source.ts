import type { ForecastRecord, Geography, ImportedRun, MetricRecord, Recommendation, Scope, DailySale, SeasonalSale, BuyerSale } from '../contracts/results'
import { ensure } from './archive'

export interface ForecastDataSource {
  listRuns(): ImportedRun[]
  getRun(runId: string): ImportedRun | undefined
  getMetrics(runId: string, scope: Scope): MetricRecord[]
  getStoreForecast(runId: string, storeId: string): ForecastRecord[]
  getAreaTrends(runId: string, areaId?: string): Geography[]
  getRecommendations(runId: string, customerId: string): Recommendation[]
  getStoreHistory(runId: string, storeId: string, start: string, end: string): DailySale[]
  getSeasonalHistory(runId: string, storeId: string, eventId: string): SeasonalSale[]
  getBuyerSales(runId: string, storeId: string, start: string, end: string): BuyerSale[]
}
export class ImportedBundleDataSource implements ForecastDataSource {
  private runs = new Map<string, ImportedRun>()
  add(run: ImportedRun) {
    const previous = this.runs.get(run.manifest.run_id)
    ensure(!previous || previous.archiveSha256 === run.archiveSha256, 'This run ID is already loaded with different content; no run was replaced')
    ensure(previous || this.runs.size < 5, 'Five runs are already loaded. Remove a run before adding another.')
    if (!previous) this.runs.set(run.manifest.run_id, run)
    return run.manifest.run_id
  }
  remove(id: string) { this.runs.delete(id) }
  listRuns() { return [...this.runs.values()] }
  getRun(id: string) { return this.runs.get(id) }
  getMetrics(id: string, scope: Scope) { return this.getRun(id)?.metrics.filter(r => r.task_scope === scope) ?? [] }
  getStoreForecast(id: string, store: string) { return this.getRun(id)?.forecasts.filter(r => r.store_id === store && r.task_scope !== 'area_category') ?? [] }
  getAreaTrends(id: string, area?: string) { return this.getRun(id)?.geography.filter(r => !area || r.area_id === area) ?? [] }
  getRecommendations(id: string, customer: string) { return this.getRun(id)?.recommendations.filter(r => r.customer_id === customer).sort((a, b) => a.rank - b.rank) ?? [] }
  getStoreHistory(id: string, store: string, start: string, end: string) { return this.getRun(id)?.storeHistory?.daily_sales.filter(r => r.store_id === store && r.date >= start && r.date <= end) ?? [] }
  getSeasonalHistory(id: string, store: string, event: string) { return this.getRun(id)?.storeHistory?.seasonal_sales.filter(r => r.store_id === store && r.event_id === event) ?? [] }
  getBuyerSales(id: string, store: string, start: string, end: string) { return this.getRun(id)?.buyerSales.filter(r => r.store_id === store && r.date >= start && r.date <= end) ?? [] }
}

/** Null is contagious: missing/censored dates never become summed zero sales. */
export function completeSum(values: (number | null)[]): number | null {
  return values.length && values.every(v => v !== null) ? values.reduce<number>((a, b) => a + b!, 0) : null
}
export const number = (value: unknown) => typeof value === 'number' ? value.toLocaleString('en-PH', { maximumFractionDigits: 3 }) : 'Unavailable'
export const title = (value: string) => value.replaceAll('_', ' ').replace(/\b\w/g, c => c.toUpperCase())
export const productKey = (product: string | null, variant: string | null) => `${product}|${variant}`
export function names(run: ImportedRun) {
  return {
    area: (id: string) => run.catalog.areas.find(r => r.area_id === id)?.barangay ?? id,
    category: (id: string) => run.catalog.categories.find(r => r.category_id === id)?.category_name ?? id,
    store: (id: string | null) => run.stores.find(r => r.store_id === id)?.store_name ?? id ?? 'All participating stores',
    product: (id: string | null, variant: string | null) => { const p = run.catalog.products.find(r => r.product_id === id && r.variant_id === variant); return p ? `${p.product_name} · ${p.variant_name}` : 'Category total' },
  }
}

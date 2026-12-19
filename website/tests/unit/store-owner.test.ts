import { readFileSync } from 'node:fs'
import { createHash } from 'node:crypto'
import JSZip from 'jszip'
import { beforeAll, describe, expect, it } from 'vitest'
import { importResults } from '../../src/data/importer'
import { historicalRankings, buyerRankings, forecastRankings } from '../../src/data/reporting'
import { ImportedBundleDataSource } from '../../src/data/source'
import type { ImportedRun } from '../../src/contracts/results'

const bytes = new Uint8Array(readFileSync('../fixtures/exports/store_intelligence_bundle.zip'))
let run: ImportedRun
beforeAll(async () => { run = await importResults(bytes) }, 60000)

describe('SO-01–06 actual Python export', () => {
  it('imports multi-year v2 history and an offline verified public map', () => {
    expect(run.manifest.schema_version).toBe('2.0.0')
    expect(run.storeHistory!.source_start_date).toBe('2024-01-01')
    expect(run.boundaries!.features).toHaveLength(40)
    expect(run.storeHistory!.seasonal_sales.some(r => r.year === 2024 && r.event_type === 'christmas')).toBe(true)
    expect(run.storeHistory!.seasonal_sales.some(r => r.year === 2025 && r.event_type === 'christmas')).toBe(true)
  })
  it('isolates store, dates, seasonal occurrences and buyer data through the data source', () => {
    const source = new ImportedBundleDataSource(); source.add(run)
    const store = run.stores[0].store_id, id = run.manifest.run_id
    const rows = source.getStoreHistory(id, store, '2024-12-01', '2024-12-31')
    expect(rows.length).toBeGreaterThan(0)
    expect(rows.every(r => r.store_id === store && r.date.startsWith('2024-12'))).toBe(true)
    const event = run.calendar.find(e => e.event_type === 'christmas' && e.date_start.startsWith('2024'))!
    expect(source.getSeasonalHistory(id, store, event.event_id).every(r => r.store_id === store && r.event_id === event.event_id)).toBe(true)
    expect(source.getBuyerSales(id, store, '2024-12-01', '2024-12-31').every(r => r.store_id === store && r.date.startsWith('2024-12'))).toBe(true)
    expect(source.getStoreHistory(id, 'not_present', '2024-01-01', '2026-11-30')).toEqual([])
  })
  it('keeps incomplete recorded sales and full-horizon rank totals distinct', () => {
    const rows = run.storeHistory!.daily_sales.filter(r => r.store_id === run.stores[0].store_id)
    const ranked = historicalRankings(rows, '2024-12-01', '2024-12-31')
    expect(ranked.length).toBeGreaterThan(0)
    const explicit = rows.find(r => r.recorded_units > 0)!
    const partial = historicalRankings([{ ...explicit, observation_status: 'partial_report' }], explicit.date, explicit.date)[0]
    expect(partial.recorded_units).toBe(explicit.recorded_units)
    expect(partial.period_complete).toBe(false)
    const own = run.forecasts.filter(r => r.store_id === run.stores[0].store_id)
    const forecast = forecastRankings(own, 'store_product')[0]
    expect(forecast.predicted_units).not.toBeNull()
    expect(forecastRankings(own.filter(r => r.horizon_day === 1), 'store_product').every(r => r.predicted_units === null)).toBe(true)
    const sum = run.forecastRankings.find(r => r.store_id === forecast.store_id && r.variant_id === forecast.variant_id)!
    expect(sum.seven_day_units).toBeCloseTo(forecast.predicted_units!, 12)
  })
  it('preserves unknown delivery totals and precomputed distinct order scopes', () => {
    const rows = run.buyerSales.filter(r => r.store_id === run.stores[0].store_id && r.task_scope === 'all')
    const ranked = buyerRankings(rows)
    expect(ranked.some(r => r.buyer_area_id === null)).toBe(true)
    expect(ranked.some(r => r.buyer_area_id !== null)).toBe(true)
    expect(ranked.reduce((n, r) => n + r.recorded_units, 0)).toBe(rows.reduce((n, r) => n + r.recorded_units, 0))
  })
  it.each([
    ['insights/store_history.json', (v: any) => { v.daily_sales[0].recorded_units = -1 }],
    ['insights/store_history.json', (v: any) => { v.seasonal_sales[0].recorded_units += 1 }],
    ['insights/buyer_sales.json', (v: any) => { v[0].buyer_area_id = 'unknown_invalid_id' }],
    ['insights/forecast_context.json', (v: any) => { v.daily_context[0].event_ids = ['invalid_event'] }],
    ['insights/forecast_context.json', (v: any) => { v.rankings[0].seven_day_units = 999999 }],
    ['geographic/buyer_areas.geojson', (v: any) => { const g = v.features[0].geometry; if (g.type === 'Polygon') g.coordinates[0][1][0] += .001; else g.coordinates[0][0][1][0] += .001 }],
  ])('rejects invalid v2 %s even with recomputed checksums', async (path, mutate) => {
    const zip = await JSZip.loadAsync(bytes), manifest = JSON.parse(await zip.file('manifest.json')!.async('string'))
    const value = JSON.parse(await zip.file(path)!.async('string')); mutate(value)
    const payload = new TextEncoder().encode(JSON.stringify(value)); zip.file(path, payload)
    const entry = manifest.files.find((f: any) => f.path === path); entry.size_bytes = payload.length; entry.sha256 = createHash('sha256').update(payload).digest('hex')
    zip.file('manifest.json', JSON.stringify(manifest))
    await expect(importResults(await zip.generateAsync({ type: 'uint8array' }))).rejects.toThrow('Result import rejected')
  }, 60000)
})

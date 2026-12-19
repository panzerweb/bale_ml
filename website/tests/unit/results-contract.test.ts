// Computed Python export is the cross-language fixture; no canned forecast values.
import { readFileSync } from 'node:fs'
import { createHash } from 'node:crypto'
import JSZip from 'jszip'
import { describe, it, expect } from 'vitest'
import { forecastSchema, metricSchema } from '../../src/contracts/results'

describe('Python result export record compatibility', () => {
  it('checks real fixture hashes and every forecast/metric record', async () => {
    const zip = await JSZip.loadAsync(readFileSync('../fixtures/exports/website_demo_bundle.zip'))
    const manifest = JSON.parse(await zip.file('manifest.json')!.async('string'))
    expect(manifest.data_kind).toBe('synthetic')
    for (const file of manifest.files) {
      const bytes = await zip.file(file.path)!.async('uint8array')
      expect(bytes.length).toBe(file.size_bytes)
      expect(createHash('sha256').update(bytes).digest('hex')).toBe(file.sha256)
    }
    let forecasts = 0
    for (const path of ['forecasts/area_categories.json', 'forecasts/store_categories.json', 'forecasts/store_products.json']) {
      const rows = JSON.parse(await zip.file(path)!.async('string'))
      for (const row of rows) forecastSchema.parse(row)
      forecasts += rows.length
    }
    const summary = JSON.parse(await zip.file('experiment_summary.json')!.async('string'))
    expect(forecasts).toBe(summary.published_rows + summary.withheld_rows)
    const metrics = JSON.parse(await zip.file('metric_comparison.json')!.async('string'))
    for (const row of metrics) metricSchema.parse(row)
    expect(metricSchema.safeParse({ ...metrics[0], value: -1, metric_name: 'MAE' }).success).toBe(false)
    expect(metricSchema.safeParse({ ...metrics[0], email: 'private' }).success).toBe(false)
  })
})

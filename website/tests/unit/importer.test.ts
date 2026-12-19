import { readFileSync, readdirSync } from 'node:fs'
import { webcrypto, createHash } from 'node:crypto'
import JSZip from 'jszip'
import { beforeAll, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { importResults, inspectCsv, inspectSource } from '../../src/data/importer'
import { inspectZip, readZip, strictJson } from '../../src/data/archive'
import { ImportedBundleDataSource, completeSum } from '../../src/data/source'
import { useRunsStore } from '../../src/stores/runs'
import { csv } from '../../src/data/download'
import type { ImportedRun } from '../../src/contracts/results'

const fixture = new Uint8Array(readFileSync('../fixtures/exports/website_demo_bundle.zip'))
const sha = (bytes: Uint8Array) => createHash('sha256').update(bytes).digest('hex')
beforeAll(() => { vi.stubGlobal('crypto', webcrypto) })
async function mutate(path: string, change: (value: any) => void) {
  const input = await JSZip.loadAsync(fixture)
  const manifest = JSON.parse(await input.file('manifest.json')!.async('string'))
  const output = new JSZip()
  for (const name of Object.keys(input.files)) {
    if (name === 'manifest.json') continue
    let bytes = await input.file(name)!.async('uint8array')
    if (name === path) {
      const data = JSON.parse(new TextDecoder().decode(bytes)); change(data)
      bytes = new TextEncoder().encode(JSON.stringify(data))
      const row = manifest.files.find((r: any) => r.path === name)
      row.sha256 = sha(bytes); row.size_bytes = bytes.length
    }
    output.file(name, bytes, { createFolders: false })
  }
  if (path === 'manifest.json') change(manifest)
  output.file('manifest.json', JSON.stringify(manifest))
  return output.generateAsync({ type: 'uint8array', compression: 'DEFLATE' })
}

describe('bounded ZIP and semantic result importer', () => {
  it('imports every computed fixture record without changing its values', async () => {
    const run = await importResults(fixture)
    const zip = await JSZip.loadAsync(fixture)
    const actual = JSON.parse(await zip.file('forecasts/store_products.json')!.async('string'))
    expect(run.forecasts.filter(r => r.task_scope === 'store_product')).toEqual(actual)
    expect(run.manifest.data_kind).toBe('synthetic')
    expect(run.forecasts.length).toBe(run.summary.published_rows + run.summary.withheld_rows)
    expect(run.metrics).toEqual(JSON.parse(await zip.file('metric_comparison.json')!.async('string')))
  })
  it.each([
    ['manifest.json', (v: any) => { v.schema_version = '2.0.0' }],
    ['manifest.json', (v: any) => { v.data_kind = 'real' }],
    ['manifest.json', (v: any) => { v.files[0].sha256 = '0'.repeat(64) }],
    ['forecasts/store_products.json', (v: any) => { v[0].predicted_units = -1 }],
    ['forecasts/store_products.json', (v: any) => { v[0].forecast_date = '2030-01-01' }],
    ['forecasts/store_products.json', (v: any) => { v[0].store_id = 'MISSING' }],
    ['forecasts/store_products.json', (v: any) => { v[0].variant_id = 'MISSING' }],
    ['forecasts/store_products.json', (v: any) => { v[0].forecast_issue_time = '2026-11-30T01:00:00+08:00' }],
    ['forecasts/store_products.json', (v: any) => { v[0].predicted_units = null; v[0].forecast_status = 'publishable' }],
    ['forecasts/store_products.json', (v: any) => { v.push(v[0]) }],
    ['forecasts/store_products.json', (v: any) => { v.pop() }],
    ['demo/stores.json', (v: any) => { v[0].email = 'private@example.org' }],
    ['demo/stores.json', (v: any) => { v[0].store_name = '<img src=x onerror=alert(1)>' }],
    ['demo/stores.json', (v: any) => { v.push(v[0]) }],
    ['metric_comparison.json', (v: any) => { v[0].rows++ }],
    ['metric_comparison.json', (v: any) => { v[0].value = -1; v[0].metric_name = 'MAE' }],
    ['history/observations.json', (v: any) => { v[0].actual_units = null; v[0].observation_status = 'observed' }],
    ['insights/customer_recommendations.json', (v: any) => { v[0].customer_id = 'MISSING' }],
    ['experiment_summary.json', (v: any) => { v.published_rows++ }],
    ['experiment_summary.json', (v: any) => { v.selected_models.store_product.validation_MAE++ }],
  ] as [string, (value: any) => void][])('rejects invalid %s even with recomputed hashes', async (path, change) => {
    await expect(importResults(await mutate(path, change))).rejects.toThrow('Result import rejected')
  })
  it('rejects missing, unexpected executable and unsafe paths before activation', async () => {
    for (const path of ['model.pkl', '../escape.json', '/absolute.json', 'C:/escape.json']) {
      const z = new JSZip(); z.file(path, '{}', { createFolders: false })
      await expect(importResults(await z.generateAsync({ type: 'uint8array' }))).rejects.toThrow()
    }
    const z = await JSZip.loadAsync(fixture); z.remove('demo/stores.json')
    await expect(importResults(await z.generateAsync({ type: 'uint8array' }))).rejects.toThrow('Missing required')
  })
  it('checks compressed/decompressed budgets, CRC, duplicate paths and JSON keys', async () => {
    expect(() => inspectZip(new Uint8Array(), () => true)).toThrow()
    expect(() => inspectZip(fixture, () => true, 18, 1)).toThrow('size budget')
    const z = new JSZip(); z.file('a.json', '{}'); z.file('b.json', '{}')
    const duplicate = await z.generateAsync({ type: 'uint8array' })
    // Equal-length raw name substitution creates duplicate central and local names.
    const changed = duplicate.slice(), pattern = new TextEncoder().encode('b.json')
    for (let i = 0; i <= changed.length - pattern.length; i++)
      if (pattern.every((byte, j) => changed[i + j] === byte)) changed[i] = 'a'.charCodeAt(0)
    expect(() => inspectZip(changed, () => true)).toThrow('Duplicate')
    const raw = await z.generateAsync({ type: 'uint8array' }); const broken = raw.slice()
    const index = new TextDecoder('latin1').decode(raw).indexOf('{}'); broken[index] ^= 1
    await expect(readZip(broken, () => true)).rejects.toThrow('CRC')
    for (const text of ['{"a":1,"a":2}', '{"__proto__":{}}', '{"a":NaN}', 'null trailing'])
      expect(() => strictJson(new TextEncoder().encode(text))).toThrow()
  })
})

describe('atomic runs and local data access', () => {
  it('retains the last good run on a rejected import and treats identical imports idempotently', async () => {
    setActivePinia(createPinia()); const store = useRunsStore()
    await store.load(fixture); const good = store.active
    await store.load(await mutate('manifest.json', v => { v.data_kind = 'real' }))
    expect(store.active).toBe(good); expect(store.runs).toHaveLength(1); expect(store.error).toContain('rejected')
    await store.load(fixture); expect(store.runs).toHaveLength(1)
  })
  it('never mixes another store or customer into selected-profile queries', async () => {
    const run = await importResults(fixture), source = new ImportedBundleDataSource(); source.add(run)
    for (const s of run.stores) expect(source.getStoreForecast(run.manifest.run_id, s.store_id).every(r => r.store_id === s.store_id)).toBe(true)
    for (const c of run.customers) expect(source.getRecommendations(run.manifest.run_id, c.customer_id).every(r => r.customer_id === c.customer_id)).toBe(true)
    expect(source.getStoreForecast(run.manifest.run_id, 'MISSING')).toEqual([])
    expect(source.getRecommendations(run.manifest.run_id, 'MISSING')).toEqual([])
    expect(() => source.add({ ...run, archiveSha256: 'different' } as ImportedRun)).toThrow('different content')
  })
  it('preserves unknowns and exact numeric values in CSV; quotes formula-like text', () => {
    expect(completeSum([1, null, 2])).toBeNull(); expect(completeSum([])).toBeNull(); expect(completeSum([0, 2.25])).toBe(2.25)
    const value = 1.23456789012345
    const text = csv([{ value, label: '=1+1', explanation: 'contains,"quotes"\nand a newline' }])
    expect(text).toContain(String(value)); expect(text).toContain("'=1+1"); expect(text).toContain('""quotes""')
  })
})

describe('raw inspector remains a separate structure preview', () => {
  it('counts quoted multiline CSV records rather than physical lines', () => {
    const result = inspectCsv(new TextEncoder().encode('name,note\r\nMika,"a\nb"\r\nCarlo,"x,y"\r\n'), 'source.csv')
    expect(result.rows).toBe(2); expect(result.preview[0]).toEqual(['Mika', 'a\nb'])
    expect(() => inspectCsv(new TextEncoder().encode('x\n"unclosed'), 'bad.csv')).toThrow('Unclosed')
  })
  it('previews the canonical input fixture without turning it into model results', async () => {
    const z = new JSZip()
    for (const n of readdirSync('../fixtures/input_v2')) if (/\.(csv|json)$/.test(n)) z.file(n, readFileSync(`../fixtures/input_v2/${n}`))
    const bytes = await z.generateAsync({ type: 'uint8array' })
    const preview = await inspectSource(bytes, 'input.zip')
    expect(preview.find(p => p.file === 'transactions.csv')?.rows).toBeGreaterThan(0)
    await expect(importResults(bytes)).rejects.toThrow()
  })
})

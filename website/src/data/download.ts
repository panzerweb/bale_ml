import { NOTICE, type ImportedRun } from '../contracts/results'

type Row = Record<string, unknown>
export function csv(rows: Row[]): string {
  if (!rows.length) return ''
  const fields = [...new Set(rows.flatMap(Object.keys))]
  const cell = (value: unknown) => {
    let text = value == null ? '' : typeof value === 'object' ? JSON.stringify(value) : String(value)
    // Preserve exact numeric values; prevent spreadsheet formula execution in text fields.
    if (typeof value !== 'number' && /^[=+\-@\t\r]/.test(text)) text = `'${text}`
    return `"${text.replaceAll('"', '""')}"`
  }
  return '\uFEFF' + [fields.map(cell).join(','), ...rows.map(row => fields.map(f => cell(row[f])).join(','))].join('\r\n') + '\r\n'
}
export function download(name: string, body: string, mime = 'text/plain') {
  const url = URL.createObjectURL(new Blob([body], { type: `${mime};charset=utf-8` }))
  const anchor = document.createElement('a'); anchor.href = url; anchor.download = name; anchor.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}
export function exportRows(run: ImportedRun, rows: Row[], format: 'csv' | 'json', name: string, filters: Record<string, string>) {
  const records = rows.map(r => ({ ...r, run_id: run.manifest.run_id, dataset_id: run.manifest.dataset_id, data_kind: 'synthetic', notice: NOTICE,
    forecast_issue_date: run.manifest.forecast_issue_date, ...Object.fromEntries(Object.entries(filters).map(([k, v]) => [`filter_${k}`, v])) }))
  download(`${name}.${format}`, format === 'csv' ? csv(records) : JSON.stringify({ exported_at: new Date().toISOString(), filters, records }, null, 2), format === 'csv' ? 'text/csv' : 'application/json')
}
const escape = (value: unknown) => String(value ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]!)
export function report(run: ImportedRun, rows: Row[], filters: Record<string, string>) {
  const fields = rows.length ? Object.keys(rows[0]) : []
  const html = `<!doctype html><html lang="en"><meta charset="utf-8"><title>Bale research report</title><style>body{font:15px system-ui;margin:32px;color:#20382e}table{border-collapse:collapse;font-size:12px}td,th{padding:8px;border:1px solid #ccc}h1{font-size:28px}p{max-width:900px}@media print{body{margin:10mm}}</style><h1>Bale imported-results report</h1><p><strong>${escape(NOTICE)}</strong></p><p>Run: ${escape(run.manifest.run_id)} · Dataset: ${escape(run.manifest.dataset_id)} · Issue: ${escape(run.manifest.forecast_issue_date)} · Exported: ${escape(new Date().toISOString())}</p><p>Source: ${escape(run.summary.source_start_date)} to ${escape(run.summary.source_end_date)}; store-origin geography; completed-sale units; independently estimated scopes.</p><p>Filters: ${escape(JSON.stringify(filters))}</p><p>${run.summary.limitations.map(escape).join('<br>')}</p><table><thead><tr>${fields.map(f => `<th>${escape(f)}</th>`).join('')}</tr></thead><tbody>${rows.map(r => `<tr>${fields.map(f => `<td>${escape(typeof r[f] === 'object' ? JSON.stringify(r[f]) : r[f])}</td>`).join('')}</tr>`).join('')}</tbody></table></html>`
  download('bale-research-report.html', html, 'text/html')
}

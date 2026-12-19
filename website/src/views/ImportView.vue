<script setup lang="ts">
import { ref } from 'vue'
import { useRunsStore } from '../stores/runs'
import { inspectSource, type SourcePreview } from '../data/importer'
import { MAX_COMPRESSED } from '../data/archive'
import DataTable from '../components/DataTable.vue'
const exampleUrl = `${import.meta.env.BASE_URL}examples/website_demo_bundle.zip`
const intelligenceUrl = `${import.meta.env.BASE_URL}examples/store_intelligence_bundle.zip`
const runs = useRunsStore()
const previews = ref<SourcePreview[]>([]), rawError = ref(''), rawBusy = ref(false)
async function results(event: Event) {
  const file = (event.target as HTMLInputElement).files?.[0]
  if (!file) return
  if (file.size > MAX_COMPRESSED) { runs.error = 'Result ZIP exceeds 128 MiB'; return }
  await runs.load(new Uint8Array(await file.arrayBuffer()))
  ;(event.target as HTMLInputElement).value = ''
}
async function example() { try { const r = await fetch(exampleUrl); if (!r.ok) throw new Error('Example asset unavailable'); await runs.load(new Uint8Array(await r.arrayBuffer())) } catch (e) { runs.error = String(e) } }
async function intelligence() { try { const r = await fetch(intelligenceUrl); if (!r.ok) throw new Error('Example asset unavailable'); await runs.load(new Uint8Array(await r.arrayBuffer())) } catch (e) { runs.error = String(e) } }
async function raw(event: Event) {
  const file = (event.target as HTMLInputElement).files?.[0]
  if (!file) return
  rawBusy.value = true; rawError.value = ''; previews.value = []
  try { if (file.size > 64 * 1024 ** 2) throw new Error('Raw preview ZIP limit is 64 MiB'); previews.value = await inspectSource(new Uint8Array(await file.arrayBuffer()), file.name) }
  catch (e) { rawError.value = e instanceof Error ? e.message : String(e) }
  finally { rawBusy.value = false; (event.target as HTMLInputElement).value = '' }
}
</script>
<template>
  <p class="eyebrow">Bale / local workspace</p><h1>Import & inspect</h1><p class="intro">Bring computed results from Colab into a local, static workspace. Your selected files stay in this browser session.</p>
  <div class="two-columns section-gap">
    <section class="panel"><span class="step">01 / Verified results</span><h2>Import forecast results</h2><p>Choose <strong>website_demo_bundle.zip</strong>. Source archives and private research bundles are rejected. Import does not train or execute models.</p>
      <label class="file-control">Forecast results ZIP<input type="file" accept=".zip" :disabled="runs.busy" @change="results"></label>
      <button class="primary" :disabled="runs.busy" @click="example">Open computed example</button><p class="fine">The small example uses actual synthetic CPU results with a four-tree verification budget, not a real-business accuracy benchmark.</p>
      <button :disabled="runs.busy" @click="intelligence">Open store intelligence example</button><p class="fine">Version 2 · small catalog with multi-year synthetic history, historical seasons and buyer-area map. Four-tree functional verification, not research accuracy evidence.</p>
      <p v-if="runs.busy" role="status">Verifying archive, hashes and record references…</p><p v-if="runs.error" class="error" role="alert">{{ runs.error }}. Your previous run remains available.</p><p v-if="runs.success" class="success" role="status">{{ runs.success }} <RouterLink to="/research/overview">Explore this run →</RouterLink></p>
    </section>
    <section class="panel"><span class="step">02 / Structure only</span><h2>Inspect raw dataset</h2><p><strong>Raw dataset imports do not train models.</strong> Preview CSV columns, row counts and up to five records per table. This is not source cleaning or forecast validation.</p><p>Avoid real private transactions on a shared computer. Previews stay in memory and are not saved or sent to a server.</p>
      <label class="file-control">Raw CSV or input ZIP<input type="file" accept=".csv,.zip" :disabled="rawBusy" @change="raw"></label><button v-if="previews.length" @click="previews = []">Clear raw preview</button>
      <p v-if="rawBusy" role="status">Reading dataset structure…</p><p v-if="rawError" class="error" role="alert">{{ rawError }}</p>
    </section>
  </div>
  <section v-if="runs.runs.length" class="panel section-gap"><h2>Session runs</h2><p>Up to five runs, held only in memory. Reloading the page clears them. Changing perspective is a simulation, not access control.</p><div v-for="run in runs.runs" :key="run.manifest.run_id" class="run-row"><div><strong>{{ run.manifest.dataset_id }}</strong><br><code>{{ run.manifest.run_id }}</code></div><div class="actions"><button @click="runs.activeId = run.manifest.run_id">Select run</button><button @click="runs.remove(run.manifest.run_id)">Remove run</button></div></div></section>
  <section v-for="preview in previews" :key="preview.file" class="panel section-gap"><h2>{{ preview.file }}</h2><p>{{ preview.rows.toLocaleString() }} data records · {{ preview.columns.length }} columns · quoted multiline fields counted as one record</p><DataTable :rows="preview.preview.map(row => Object.fromEntries(preview.columns.map((column, i) => [column, row[i] ?? ''])))" :caption="preview.file + ' · local raw preview (strings truncated at 500 characters)'" /></section>
</template>

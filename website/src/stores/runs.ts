import { computed, markRaw, ref, shallowRef } from 'vue'
import { defineStore } from 'pinia'
import { ImportedBundleDataSource } from '../data/source'
import { importResults } from '../data/importer'

export const useRunsStore = defineStore('runs', () => {
  const source = markRaw(new ImportedBundleDataSource())
  const runs = shallowRef(source.listRuns())
  const activeId = ref(''), busy = ref(false), error = ref(''), success = ref('')
  const active = computed(() => runs.value.find(r => r.manifest.run_id === activeId.value))
  async function load(bytes: Uint8Array) {
    if (busy.value) return
    busy.value = true; error.value = ''; success.value = ''
    try {
      const verified = await importResults(bytes)
      const id = source.add(markRaw(verified))
      runs.value = source.listRuns(); activeId.value = id
      success.value = `Verified ${verified.manifest.dataset_id}; ${verified.forecasts.length} daily forecast records loaded locally.`
    } catch (e) { error.value = e instanceof Error ? e.message : String(e) }
    finally { busy.value = false }
  }
  function remove(id: string) {
    source.remove(id); runs.value = source.listRuns()
    if (activeId.value === id) activeId.value = runs.value[0]?.manifest.run_id ?? ''
    success.value = ''; error.value = ''
  }
  return { source, runs, activeId, active, busy, error, success, load, remove }
})

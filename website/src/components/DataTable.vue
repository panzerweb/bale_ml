<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { number, title } from '../data/source'
const props = defineProps<{ rows: object[]; columns?: string[]; caption: string }>()
const page = ref(0)
const columns = computed(() => props.columns ?? [...new Set(props.rows.flatMap(Object.keys))])
const visible = computed(() => props.rows.slice(page.value * 25, (page.value + 1) * 25) as Record<string, unknown>[])
const format = (v: unknown) => v === null || v === undefined ? 'Unavailable' : typeof v === 'number' ? number(v) : typeof v === 'object' ? JSON.stringify(v) : String(v)
watch(() => props.rows, () => { page.value = 0 })
</script>
<template>
  <div v-if="!rows.length" class="empty">No matching records. Change the filters or import a run with this evidence.</div>
  <template v-else>
    <div class="table-scroll" tabindex="0" :aria-label="caption">
      <table><caption>{{ caption }} · {{ rows.length }} records</caption><thead><tr><th v-for="column in columns" :key="column" scope="col">{{ title(column) }}</th></tr></thead>
        <tbody><tr v-for="(row, i) in visible" :key="i"><td v-for="column in columns" :key="column" :data-value="typeof row[column] === 'object' ? JSON.stringify(row[column]) : String(row[column] ?? '')" :title="String(row[column] ?? '')">{{ format(row[column]) }}</td></tr></tbody>
      </table>
    </div>
    <div v-if="rows.length > 25" class="pagination"><button :disabled="page === 0" @click="page--">Previous</button><span>Page {{ page + 1 }} of {{ Math.ceil(rows.length / 25) }}</span><button :disabled="(page + 1) * 25 >= rows.length" @click="page++">Next</button></div>
  </template>
</template>

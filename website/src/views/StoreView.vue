<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useRunsStore } from '../stores/runs'
import { completeSum, names, number, productKey, title } from '../data/source'
import { exportRows } from '../data/download'
import type { ForecastRecord } from '../contracts/results'
import DataTable from '../components/DataTable.vue'
import ResultChart from '../components/ResultChart.vue'
import NoRun from '../components/NoRun.vue'
import StoreIntelligence from '../components/StoreIntelligence.vue'
import { forecastRankings } from '../data/reporting'
const runs = useRunsStore(), route = useRoute(), router = useRouter()
const category = ref(''), horizon = ref(''), status = ref(''), search = ref(''), chartProduct = ref('')
const product = ref('')
const run = computed(() => runs.active)
const section = computed(() => String(route.meta.storeSection ?? 'overview'))
const storeId = computed(() => typeof route.params.storeId === 'string' && route.params.storeId ? route.params.storeId : run.value?.stores[0]?.store_id ?? '')
const store = computed(() => run.value?.stores.find(r => r.store_id === storeId.value))
const roster = computed(() => run.value?.stores.filter(r => r.store_name.toLowerCase().includes(search.value.toLowerCase())) ?? [])
const labels = computed(() => run.value ? names(run.value) : null)
const own = computed(() => run.value ? runs.source.getStoreForecast(run.value.manifest.run_id, storeId.value) : [])
const rows = computed(() => own.value.filter(r => (!category.value || r.category_id === category.value) && (!horizon.value || r.horizon_day === Number(horizon.value)) && (!status.value || r.forecast_status === status.value) && (r.task_scope !== 'store_product' || !product.value || productKey(r.product_id, r.variant_id) === product.value)))
const productOptions = computed(() => [...new Set(own.value.filter(r => r.task_scope === 'store_product' && (!category.value || r.category_id === category.value)).map(r => productKey(r.product_id, r.variant_id)))])
const displayRows = computed(() => rows.value.map(r => ({ ...r, store_name: labels.value!.store(r.store_id), category_name: labels.value!.category(r.category_id), product_name: labels.value!.product(r.product_id, r.variant_id) })))
function aggregate(scope: string) {
  const groups = new Map<string, ForecastRecord[]>()
  for (const r of rows.value.filter(r => r.task_scope === scope)) {
    const id = scope === 'store_product' ? productKey(r.product_id, r.variant_id) : r.category_id
    groups.set(id, [...(groups.get(id) ?? []), r])
  }
  return [...groups].map(([id, rs]) => ({ id, name: scope === 'store_product' ? labels.value!.product(rs[0].product_id, rs[0].variant_id) : labels.value!.category(id),
    predicted_units: completeSum(rs.map(r => r.predicted_units)), unit_label: rs[0].unit_label, dates: rs.length,
    published_dates: rs.filter(r => r.forecast_status === 'publishable').length,
    coverage: rs.every(r => r.forecast_status === 'publishable') ? 'complete_for_selected_rows' : 'withheld_dates_not_zero' }))
    .sort((a, b) => (b.predicted_units ?? -1) - (a.predicted_units ?? -1))
}
const products = computed(() => aggregate('store_product')), categories = computed(() => aggregate('store_category'))
const upcoming = computed(() => {
  if (!run.value) return []
  const ranks = run.value.manifest.schema_version === '2.0.0'
    ? run.value.forecastRankings.filter(r => r.store_id === storeId.value).map(r => ({ ...r, predicted_units: r.seven_day_units, published_dates: r.published_days, limitation_codes: r.seven_day_units === null ? ['withheld_dates_not_zero'] : [] }))
    : [...forecastRankings(own.value, 'store_product'), ...forecastRankings(own.value, 'store_category')]
  return ranks.map(r => ({ ...r, name: r.task_scope === 'store_product' ? labels.value!.product(r.product_id, r.variant_id) : labels.value!.category(r.category_id) }))
})
const picked = computed(() => products.value.find(p => p.id === chartProduct.value) ?? products.value[0])
const series = computed(() => {
  const pickedId = picked.value?.id
  const forecasts = rows.value.filter(r => r.task_scope === 'store_product' && productKey(r.product_id, r.variant_id) === pickedId).sort((a, b) => a.forecast_date.localeCompare(b.forecast_date))
  const observations = run.value?.history.filter(r => r.task_scope === 'store_product' && r.store_id === storeId.value && productKey(r.product_id, r.variant_id) === pickedId).sort((a, b) => a.date.localeCompare(b.date)) ?? []
  return [...observations.map(r => ({ date: r.date, actual_units: r.actual_units, predicted_units: null as number | null, status: r.observation_status })), ...forecasts.map(r => ({ date: r.forecast_date, actual_units: null as number | null, predicted_units: r.predicted_units, status: r.forecast_status }))]
})
const curve = computed(() => ({ legend: { top: 0 }, grid: { left: 65, right: 20, top: 50, bottom: 60 }, xAxis: { type: 'category', data: series.value.map(r => r.date) }, yAxis: { type: 'value', name: picked.value?.unit_label ?? 'Item units' }, series: [
  { type: 'line', name: 'Observed recorded units', data: series.value.map(r => r.actual_units), connectNulls: false },
  { type: 'line', name: 'Predicted units', data: series.value.map(r => r.predicted_units), connectNulls: false, lineStyle: { type: 'dashed' } },
] }))
const categoryChart = computed(() => ({ grid: { left: 65, right: 20, top: 30, bottom: 90 }, xAxis: { type: 'category', data: categories.value.map(r => r.name), axisLabel: { rotate: 20, width: 120, overflow: 'truncate' } }, yAxis: { type: 'value', name: 'Sellable item units' }, series: [{ type: 'bar', data: categories.value.map(r => r.predicted_units), name: 'Independently estimated category units' }] }))
const context = computed(() => run.value?.geography.filter(r => r.area_id === store.value?.area_id && (!category.value || r.category_id === category.value)).map(r => ({ ...r, category_name: labels.value!.category(r.category_id) })) ?? [])
const calendar = computed(() => run.value?.calendar.filter(r => r.is_active === 'true' && (r.geographic_scope === 'global' || r.geographic_scope === 'store' && r.scope_id === storeId.value || r.geographic_scope === 'area' && r.scope_id === store.value?.area_id) && r.date_end >= run.value!.manifest.forecast_issue_date) ?? [])
watch(() => runs.activeId, () => { category.value = ''; horizon.value = ''; status.value = ''; chartProduct.value = ''; search.value = ''; product.value = ''; if (route.params.storeId) void router.replace('/stores') })
watch([category, storeId], () => { product.value = ''; chartProduct.value = '' })
function select(event: Event) { chartProduct.value = ''; void router.push('/stores/' + (event.target as HTMLSelectElement).value + (section.value === 'overview' ? '' : '/' + section.value)) }
function save(format: 'csv' | 'json') { if (run.value) exportRows(run.value, displayRows.value, format, 'bale-store-forecasts', { store_id: storeId.value, category: category.value || 'all', product: product.value || 'all', horizon: horizon.value || '1–7', status: status.value || 'all' }) }
</script>
<template><p class="eyebrow">Bale / store perspective</p><h1>Store workspace</h1><NoRun v-if="!run" /><template v-else>
  <div class="filter-bar section-gap"><label>Find a store<input v-model="search" type="search" placeholder="Search store names"></label><label>Simulated store<select :value="storeId" @change="select"><option v-for="r in roster" :key="r.store_id" :value="r.store_id">{{ r.store_name }}</option></select></label></div>
  <p v-if="!store" class="error" role="alert">This store is not present in the active run. Choose a store from this run.</p>
  <template v-else><section class="store-banner section-gap"><span class="step">{{ labels!.area(store.area_id) }} · Participating store</span><h2>{{ store.store_name }}</h2><p>Own-store forecasts only · issue {{ run.manifest.forecast_issue_date }} · <strong>Inventory data unavailable</strong>. No stock alerts are inferred.</p></section>
    <nav class="actions section-gap" aria-label="Store intelligence views"><RouterLink :to="'/stores/' + storeId">Overview</RouterLink><RouterLink :to="'/stores/' + storeId + '/seasons'">Seasonal Demand</RouterLink><RouterLink :to="'/stores/' + storeId + '/geography'">Geographic Sales</RouterLink></nav>
    <StoreIntelligence :key="run.manifest.run_id + storeId + section" :run="run" :store-id="storeId" :section="section" />
    <template v-if="section === 'overview'">
    <section class="panel section-gap"><h2>Overall upcoming seven-day rankings</h2><p>All eligible store products and categories, ranked separately. These totals always cover all seven days; the filters below affect daily details only. Quantities count sellable items/packages, never combined physical mass.</p><DataTable :rows="upcoming.filter(r => r.task_scope === 'store_product')" :columns="['name', 'predicted_units', 'unit_label', 'published_dates', 'limitation_codes']" caption="Overall seven-day product ranking" /><DataTable :rows="upcoming.filter(r => r.task_scope === 'store_category')" :columns="['name', 'predicted_units', 'unit_label', 'published_dates', 'limitation_codes']" caption="Overall seven-day category ranking" /></section>
    <div class="filter-bar section-gap"><label>Store category<select v-model="category"><option value="">All store categories</option><option v-for="id in [...new Set(own.map(r => r.category_id))]" :key="id" :value="id">{{ labels!.category(id) }}</option></select></label><label>Forecast horizon<select v-model="horizon"><option value="">All 7 days</option><option v-for="n in 7" :key="n" :value="String(n)">Day {{ n }}</option></select></label><label>Forecast status<select v-model="status"><option value="">All statuses</option><option value="publishable">Publishable</option><option value="withheld">Withheld</option></select></label></div>
    <p class="fine">Rankings below cover the selected dates and status rows. An unavailable total includes withheld dates; it is not zero. Product variants retain their unit labels, and category totals are independently estimated.</p>
    <label class="profile-select section-gap">Product / variant filter<select v-model="product"><option value="">All selected-store products</option><option v-for="id in productOptions" :key="id" :value="id">{{ labels!.product(id.split('|')[0], id.split('|')[1]) }}</option></select></label><p class="fine">The product filter applies to product records. Independently estimated category forecasts remain visible.</p>
    <ResultChart :option="categoryChart" label="Own-store category forecasts for selected dates" :empty="!categories.length" /><DataTable :rows="categories" :columns="['name', 'predicted_units', 'unit_label', 'dates', 'published_dates', 'coverage']" caption="Selected-store category ranking" />
    <section class="panel section-gap"><h2>Products for the selected dates</h2><DataTable :rows="products" :columns="['name', 'predicted_units', 'unit_label', 'dates', 'published_dates', 'coverage']" caption="Selected-store product/variant ranking" /></section>
    <section class="panel section-gap"><label>Product curve<select v-model="chartProduct"><option value="">Highest ranked selected product</option><option v-for="r in products" :key="r.id" :value="r.id">{{ r.name }}</option></select></label><ResultChart :option="curve" :label="'Observed vs forecast · ' + (picked?.name ?? 'No product')" :empty="!series.length" /><DataTable :rows="series" caption="Exact dates and units underlying the product curve; nulls are gaps" /></section>
    <section class="panel section-gap"><h2>Daily forecast details</h2><DataTable :rows="displayRows" :columns="['store_name', 'task_scope', 'category_name', 'product_name', 'forecast_date', 'horizon_day', 'predicted_units', 'unit_label', 'method', 'forecast_status', 'limitation_codes']" caption="Filtered forecasts for this store only" /><div class="actions section-gap"><button :disabled="!rows.length" @click="save('csv')">Download store CSV</button><button :disabled="!rows.length" @click="save('json')">Download store JSON</button></div></section>
    <div class="two-columns section-gap"><section class="panel"><h2>Local area context</h2><p>Participating stores in {{ labels!.area(store.area_id) }}; these are area observations, separate from the store's own rankings.</p><DataTable :rows="context" :columns="['category_name', 'recent_units', 'prior_units', 'change_pct', 'participating_stores', 'observed_days_7', 'status']" caption="Observed area context" /></section><section class="panel"><h2>Configured seasons and campaigns</h2><p>Known overlapping events provide context. They do not recalculate these imported forecasts.</p><DataTable :rows="calendar" :columns="['event_name', 'date_start', 'date_end', 'geographic_scope']" caption="Global and matching local events known at issuance" /></section></div>
    </template>
  </template>
</template></template>

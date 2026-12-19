<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { useRunsStore } from '../stores/runs'
import type { Scope } from '../contracts/results'
import { names, number, title } from '../data/source'
import { exportRows, report } from '../data/download'
import DataTable from '../components/DataTable.vue'
import ResultChart from '../components/ResultChart.vue'
import NoRun from '../components/NoRun.vue'
const runs = useRunsStore(), route = useRoute()
const section = computed(() => String(route.meta.section ?? 'overview'))
const sections = ['overview', 'quality', 'models', 'features', 'geography', 'seasons', 'export']
const scope = ref<Scope>('store_product'), stage = ref<'validation' | 'test'>('validation'), metric = ref('MAE'), method = ref(''), category = ref(''), area = ref(''), comparisonId = ref('')
const run = computed(() => runs.active)
const labels = computed(() => run.value ? names(run.value) : null)
const metrics = computed(() => run.value?.metrics.filter(r => r.task_scope === scope.value && r.stage === stage.value && r.metric_name === metric.value && (!method.value || r.method === method.value)) ?? [])
const algorithms = computed(() => [...new Set(run.value?.metrics.map(r => r.method) ?? [])])
const chosen = computed(() => run.value?.summary.selected_models[scope.value])
const foldRows = computed(() => run.value?.backtests.filter(r => r.task_scope === scope.value && r.stage === stage.value && r.method === (method.value || chosen.value?.method) && r.ablation === (method.value && method.value !== chosen.value?.method ? run.value!.metrics.find(m => m.method === method.value && m.task_scope === scope.value)?.ablation : chosen.value?.ablation)) ?? [])
const ablations = computed(() => run.value?.ablations.filter(r => r.task_scope === scope.value && (!method.value || r.method === method.value)) ?? [])
const geography = computed(() => run.value?.geography.filter(r => (!category.value || r.category_id === category.value) && (!area.value || r.area_id === area.value)).map(r => ({ ...r, area_name: labels.value!.area(r.area_id), category_name: labels.value!.category(r.category_id) })) ?? [])
const seasons = computed(() => run.value?.seasons.historical_sales.filter(r => !category.value || r.category_id === category.value).map(r => ({ ...r, category_name: labels.value!.category(r.category_id) })) ?? [])
const refusals = computed(() => run.value?.forecasts.filter(r => r.forecast_status === 'withheld') ?? [])
const qualityRows = computed(() => Object.entries(run.value?.quality.tables ?? {}).map(([table, values]) => ({ table, ...values })))
const filters = computed(() => ({ section: section.value, scope: scope.value, stage: stage.value, metric: metric.value, method: method.value || 'all', category: category.value || 'all', area: area.value || 'all' }))
const exportData = computed(() => section.value === 'quality' ? qualityRows.value : section.value === 'features' ? ablations.value : section.value === 'geography' ? geography.value : section.value === 'seasons' ? seasons.value : metrics.value)
function save(format: 'csv' | 'json') { if (run.value) exportRows(run.value, exportData.value, format, 'bale-research', filters.value) }
function printReport() { if (run.value) report(run.value, exportData.value, filters.value) }
const bar = (labels: string[], values: (number | null)[], name: string) => ({ grid: { left: 70, right: 24, bottom: 100, top: 30 }, xAxis: { type: 'category', data: labels, axisLabel: { rotate: 25, width: 100, overflow: 'truncate' } }, yAxis: { type: 'value', name }, series: [{ type: 'bar', data: values, name, itemStyle: { borderRadius: [4, 4, 0, 0] } }] })
const metricOption = computed(() => bar(metrics.value.map(r => `${title(r.method)} / ${r.ablation}`), metrics.value.map(r => r.value), `${metric.value}${metric.value === 'WAPE' ? ' (%)' : ' (item units)'}`))
const foldOption = computed(() => ({ legend: { top: 0 }, grid: { left: 65, right: 24, bottom: 60, top: 50 }, xAxis: { type: 'category', data: foldRows.value.map(r => r.forecast_date) }, yAxis: { type: 'value', name: 'Recorded item units' }, series: [
  { type: 'line', name: 'Observed on common scored keys', data: foldRows.value.map(r => r.actual_units_sum), connectNulls: false },
  { type: 'line', name: 'Predicted on same keys', data: foldRows.value.map(r => r.predicted_units_sum), connectNulls: false },
] }))
const ablationOption = computed(() => bar(ablations.value.map(r => `${title(r.method)} / ${r.ablation}`), ablations.value.map(r => r.MAE), 'Validation MAE'))
const geographicOption = computed(() => bar(geography.value.map(r => `${r.area_name} / ${r.category_name}`), geography.value.map(r => r.recent_units), 'Observed last 7 days'))
const seasonOption = computed(() => bar(seasons.value.map(r => `${r.category_name} / ${title(r.event_type)}`), seasons.value.map(r => r.mean_units), 'Mean observed area/day units'))
const overlapRows = computed(() => {
  if (!run.value) return []
  const issue = Date.parse(run.value.manifest.forecast_issue_date + 'T00:00:00Z')
  const start = Math.max(Date.parse(run.value.summary.source_start_date + 'T00:00:00Z'), issue - 89 * 86400_000)
  const out: { date: string; overlapping_global_periods: number; event_names: string[] }[] = []
  for (let date = start; date <= issue + 7 * 86400_000; date += 86400_000) {
    const day = new Date(date).toISOString().slice(0, 10)
    const periods = run.value.calendar.filter(r => r.is_active === 'true' && r.geographic_scope === 'global' && r.date_start <= day && r.date_end >= day)
    out.push({ date: day, overlapping_global_periods: periods.length, event_names: periods.map(r => r.event_name) })
  }
  return out
})
const overlapOption = computed(() => ({ grid: { left: 60, right: 20, top: 30, bottom: 60 }, xAxis: { type: 'category', data: overlapRows.value.map(r => r.date) }, yAxis: { type: 'value', minInterval: 1, name: 'Global periods' }, series: [{ type: 'line', name: 'Simultaneous configured global periods', step: 'middle', data: overlapRows.value.map(r => r.overlapping_global_periods) }] }))
const errorOption = computed(() => bar(foldRows.value.map(r => r.forecast_date), foldRows.value.map(r => r.MAE), 'Daily MAE (scored keys)'))
const comparison = computed(() => runs.runs.find(r => r.manifest.run_id === comparisonId.value))
watch(() => runs.activeId, () => { method.value = ''; category.value = ''; area.value = ''; comparisonId.value = '' })
const comparisonRows = computed(() => [run.value, comparison.value].filter(Boolean).flatMap(r => r!.metrics.filter(m => m.task_scope === scope.value && m.stage === stage.value && m.metric_name === metric.value && m.method === r!.summary.selected_models[scope.value].method && m.ablation === r!.summary.selected_models[scope.value].ablation).map(m => ({ ...m, dataset_id: r!.manifest.dataset_id, source_start: r!.summary.source_start_date, source_end: r!.summary.source_end_date }))))
</script>
<template>
  <p class="eyebrow">Bale / research workspace</p><h1>{{ section === 'overview' ? 'Research workspace' : title(section) }}</h1>
  <nav class="subnav" aria-label="Research sections"><RouterLink v-for="item in sections" :key="item" :to="'/research/' + item">{{ title(item) }}</RouterLink></nav>
  <NoRun v-if="!run" />
  <template v-else>
    <div class="filter-bar section-gap">
      <label>Task scope<select v-model="scope"><option value="area_category">Area / category</option><option value="store_category">Store / category</option><option value="store_product">Store / product variant</option></select></label>
      <label v-if="['overview', 'models', 'export'].includes(section)">Evaluation stage<select v-model="stage"><option value="validation">Validation (selection)</option><option value="test">Final test (reporting only)</option></select></label>
      <label v-if="['models', 'features', 'export'].includes(section)">Algorithm<select v-model="method"><option value="">All algorithms</option><option v-for="name in algorithms" :key="name" :value="name">{{ title(name) }}</option></select></label>
      <label v-if="['overview', 'models', 'export'].includes(section)">Metric<select v-model="metric"><option>MAE</option><option>RMSE</option><option>bias</option><option>WAPE</option></select></label>
      <template v-if="['geography', 'seasons'].includes(section)"><label>Category<select v-model="category"><option value="">All categories</option><option v-for="r in run.catalog.categories" :key="r.category_id" :value="r.category_id">{{ r.category_name }}</option></select></label></template>
      <label v-if="section === 'geography'">Barangay<select v-model="area"><option value="">All participating areas</option><option v-for="r in run.catalog.areas" :key="r.area_id" :value="r.area_id">{{ r.barangay }}</option></select></label>
    </div>
    <template v-if="section === 'overview'">
      <div class="four-columns section-gap"><article class="stat"><span>Participating stores</span><strong>{{ run.stores.length }}</strong></article><article class="stat"><span>Catalog variants</span><strong>{{ run.catalog.products.length }}</strong></article><article class="stat"><span>Published daily forecasts</span><strong>{{ run.summary.published_rows.toLocaleString() }}</strong></article><article class="stat"><span>Withheld daily forecasts</span><strong>{{ run.summary.withheld_rows.toLocaleString() }}</strong></article></div>
      <section class="panel section-gap"><h2>One run, explicit provenance</h2><dl class="details"><dt>Dataset</dt><dd>{{ run.manifest.dataset_id }}</dd><dt>Source dates</dt><dd>{{ run.summary.source_start_date }} → {{ run.summary.source_end_date }}</dd><dt>Forecast issue</dt><dd>{{ run.summary.forecast_issue_time }}</dd><dt>Export generated</dt><dd>{{ run.manifest.generated_at_utc }}</dd><dt>Source revision</dt><dd><code>{{ run.manifest.source_revision ?? 'Unavailable' }}</code> · {{ run.manifest.source_working_tree_dirty ? 'uncommitted source changes included' : 'recorded source tree' }}</dd><dt>Feature version</dt><dd>{{ run.manifest.feature_version }}</dd><dt>Budget</dt><dd>{{ run.summary.settings.trees }} trees · {{ run.summary.settings.max_training_origins }} sampled training origins · {{ run.summary.settings.validation_folds }} validation folds · seed {{ run.summary.random_seed ?? 'not recorded' }}</dd></dl><p>Forecasts estimate sellable item/package units. Scopes are independently estimated; category totals may differ from summed product estimates.</p></section>
      <section class="panel section-gap"><h2>Frozen validation choices</h2><DataTable :rows="Object.entries(run.summary.selected_models).map(([task_scope, choice]) => ({ task_scope, ...choice }))" caption="Validation-selected methods; not selected using final test scores" /></section>
      <section class="panel section-gap"><h2>Chronological design</h2><p class="timeline">Earlier known history → training origins → validation selection → untouched final week → frozen-choice publication refit</p><DataTable :rows="[{ stage: 'Training origins', dates: run.summary.schedule.training_origins }, { stage: 'Validation issue dates', dates: run.summary.schedule.validation_issues }, { stage: 'Final test', dates: [run.summary.schedule.test_start, run.summary.schedule.test_end] }]" caption="Actual dates from this experiment" /></section>
      <section class="panel section-gap"><h2>Compare imported runs</h2><label>Comparison run<select v-model="comparisonId"><option value="">Choose a second run</option><option v-for="other in runs.runs.filter(r => r.manifest.run_id !== run!.manifest.run_id)" :key="other.manifest.run_id" :value="other.manifest.run_id">{{ other.manifest.dataset_id }} · {{ other.manifest.run_id }}</option></select></label><p>Comparisons are descriptive. Datasets may overlap or differ in scale, groups, periods and scored keys. Raw MAE across unlike populations is not a universal model ranking. Related synthetic scenarios are not independent trials.</p><DataTable v-if="comparison" :rows="comparisonRows" caption="Selected methods in active and comparison runs; scope/stage filters apply" /><p v-else>Import another result ZIP to compare two runs.</p></section>
      <section class="panel section-gap"><h2>Interpretation limits</h2><ul><li v-for="line in run.summary.limitations" :key="line">{{ line }}</li></ul></section>
    </template>
    <template v-else-if="section === 'quality'">
      <section class="panel section-gap"><h2>Cleaning audit</h2><p>Counts are from Python as-of cleaning. Individual quarantine records stay in the private research ZIP.</p><p>Behavior telemetry {{ run.quality.behavior_available ? 'supplied' : 'unavailable; A3 disabled' }} · blocked observations {{ run.quality.blocked_observations }} · global publication block {{ run.quality.global_block ? 'yes' : 'no' }}</p><DataTable :rows="qualityRows" caption="Source-table cleaning counts" /></section>
      <section class="panel section-gap"><h2>Coverage and withheld forecasts</h2><p>Observed zero is distinct from missing/partial reporting, closure, stockout or insufficient history. Null predictions are deliberate refusals.</p><DataTable :rows="refusals" :columns="['task_scope', 'store_id', 'category_id', 'product_id', 'forecast_date', 'predicted_units', 'coverage_status', 'limitation_codes']" caption="Actual refused daily forecasts" /></section>
    </template>
    <template v-else-if="section === 'models'">
      <p class="section-gap">{{ stage === 'validation' ? 'Validation selects the method and ablation.' : 'Only the frozen validation choice and its fixed baseline are evaluated on the final test. The test does not choose a replacement.' }} WAPE is unavailable when total actual units are zero. Bias = predicted − actual. Counts and scored-key digests define the comparison population.</p>
      <ResultChart :option="metricOption" :label="title(stage) + ' · ' + metric + ' by method / ablation'" :empty="!metrics.length" /><DataTable :rows="metrics" caption="Measured model comparisons" />
      <ResultChart :option="foldOption" label="Chronological scored actual vs predicted totals" :empty="!foldRows.length" /><ResultChart :option="errorOption" label="Daily error over the scored evaluation dates" :empty="!foldRows.length" /><p class="fine">Curves use the selected method/ablation unless another algorithm is chosen; totals use only the exported common scored keys, not all city sales.</p><DataTable :rows="foldRows" caption="Backtest values underlying the curves and daily MAE" />
    </template>
    <template v-else-if="section === 'features'">
      <p class="section-gap">A0: history and basic calendar. A1: + seasons. A2: + store-origin geography. A3: + historical aggregate behavior when supplied. These are measured ablations, not feature importance or causal effects. Negative improvement means worse validation MAE.</p><ResultChart :option="ablationOption" label="Validation feature ablations" :empty="!ablations.length" /><DataTable :rows="ablations" caption="Ablation scores and measured differences from A0" />
      <section class="panel section-gap"><h2>Seasonal training coverage</h2><p>A configured future flag does not prove a learned holiday response. Sampled supervised origins may omit Christmas or other seasonal target weeks.</p><DataTable :rows="Object.entries(run.summary.training_calendar_coverage?.[scope] ?? {}).map(([feature, coverage]) => ({ feature, ...coverage }))" caption="Known and positive seasonal training examples" /></section><section class="panel section-gap"><h2>Feature dictionary</h2><DataTable :rows="run.features" caption="Feature availability, knowledge rules and missing-value policies" /></section>
    </template>
    <template v-else-if="section === 'geography'">
      <p class="section-gap">Store-origin recorded sales from participating stores only. These are not buyer delivery locations or citywide population estimates. No coordinates are invented; a comparison chart replaces a map.</p><ResultChart :option="geographicOption" label="Last seven days of observed category units by barangay" :empty="!geography.length" /><DataTable :rows="geography" caption="Area trends with observed-day and participating-store coverage" />
    </template>
    <template v-else-if="section === 'seasons'">
      <ResultChart :option="overlapOption" label="Global event overlap · last 90 source days and seven forecast days" :empty="!run.calendar.length" /><DataTable v-if="run.calendar.length" :rows="overlapRows" caption="Calendar-derived overlap counts, not recomputed sales predictions" />
      <p class="section-gap">Configured periods can overlap. Historical means are descriptive, not causal uplift or recomputed predictions. Local campaigns retain their store/area scope.</p><ResultChart :option="seasonOption" label="Observed seasonal period means by category" :empty="!seasons.length" /><DataTable :rows="seasons" caption="Observed seasonal samples and means; overlapping periods" /><section class="panel section-gap"><h2>Event calendar and overlaps</h2><DataTable :rows="run.calendar.map(r => ({ ...r, scope_name: r.geographic_scope === 'store' ? labels!.store(r.scope_id) : r.geographic_scope === 'area' ? labels!.area(r.scope_id) : 'Global configured period' }))" caption="Calendar periods; same dates can belong to multiple events" /></section>
    </template>
    <template v-else><section class="panel section-gap"><h2>Export the active research view</h2><p>Choose task scope, stage, method and metric above. CSV/JSON downloads preserve the exact stored numeric values and add run/source metadata. Reports are local printable HTML; open the downloaded report and use browser Print to PDF.</p><DataTable :rows="metrics" caption="Rows to include in this research export" /></section></template>
    <div class="actions section-gap"><button :disabled="!exportData.length" @click="save('csv')">Download filtered CSV</button><button :disabled="!exportData.length" @click="save('json')">Download filtered JSON</button><button @click="printReport">Download printable report</button></div>
  </template>
</template>

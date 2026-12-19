<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import * as echarts from 'echarts/core'
import { BarChart, LineChart, ScatterChart, MapChart } from 'echarts/charts'
import { GridComponent, TooltipComponent, LegendComponent, TitleComponent, AriaComponent, DataZoomComponent, VisualMapComponent } from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'
import type { EChartsCoreOption } from 'echarts/core'
echarts.use([BarChart, LineChart, ScatterChart, MapChart, VisualMapComponent, GridComponent, TooltipComponent, LegendComponent, TitleComponent, AriaComponent, DataZoomComponent, CanvasRenderer])
const props = defineProps<{ option: EChartsCoreOption; label: string; empty?: boolean }>()
const element = ref<HTMLDivElement>()
let chart: echarts.ECharts | undefined, observer: ResizeObserver | undefined
const draw = () => chart?.setOption({ animation: false, aria: { enabled: true, label: { description: props.label + '. Values are also available in the adjacent table. Missing map observations are unavailable, not confirmed zero.' } }, color: ['#32634b', '#c28848', '#607ea8', '#a86464'], ...props.option,
  tooltip: { trigger: 'axis', renderMode: 'richText', confine: true, ...(props.option.tooltip && typeof props.option.tooltip === 'object' && !Array.isArray(props.option.tooltip) ? props.option.tooltip : {}) } }, { notMerge: true })
onMounted(() => { if (element.value) { chart = echarts.init(element.value); draw(); observer = new ResizeObserver(() => chart?.resize()); observer.observe(element.value) } })
watch(() => props.option, draw, { deep: true })
onBeforeUnmount(() => { observer?.disconnect(); chart?.dispose() })
function image() {
  if (!chart) return
  const anchor = document.createElement('a'); anchor.download = 'bale-imported-chart.png'; anchor.href = chart.getDataURL({ type: 'png', pixelRatio: 2, backgroundColor: '#fff' }); anchor.click()
}
</script>
<template><section class="chart-panel"><div class="chart-heading"><h3>{{ label }}</h3><button v-if="!empty" class="quiet" @click="image">Download chart PNG</button></div><p v-if="empty" class="empty">No measured records for this chart.</p><div v-show="!empty" ref="element" class="chart" role="img" :aria-label="label + '. Values are also available in the adjacent table.'"></div></section></template>

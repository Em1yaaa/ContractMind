<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { init, use } from 'echarts/core'
import { LineChart, PieChart, BarChart } from 'echarts/charts'
import { GridComponent, TooltipComponent, LegendComponent, AriaComponent } from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'
import type { EChartsOption } from 'echarts'
use([
  LineChart,
  PieChart,
  BarChart,
  GridComponent,
  TooltipComponent,
  LegendComponent,
  AriaComponent,
  CanvasRenderer,
])
const props = defineProps<{ option: EChartsOption; label: string; height?: number | string }>()
const chartHeight = computed(() =>
  typeof props.height === 'number' ? `${props.height}px` : props.height || '240px',
)
const element = ref<HTMLDivElement>(),
  failed = ref(false)
let chart: ReturnType<typeof init> | undefined, observer: ResizeObserver | undefined
function render() {
  try {
    chart?.setOption(
      {
        animation: !window.matchMedia('(prefers-reduced-motion: reduce)').matches,
        aria: { enabled: true },
        ...props.option,
      },
      true,
    )
  } catch {
    failed.value = true
  }
}
onMounted(() => {
  try {
    if (element.value) {
      chart = init(element.value)
      render()
      observer = new ResizeObserver(() => chart?.resize())
      observer.observe(element.value)
    }
  } catch {
    failed.value = true
  }
})
watch(() => props.option, render, { deep: true })
onBeforeUnmount(() => {
  observer?.disconnect()
  chart?.dispose()
})
</script>
<template>
  <div v-if="failed" class="muted chart-fallback">图表暂不可用，请查看下方数据。</div>
  <div
    v-else
    ref="element"
    role="img"
    :aria-label="label"
    :style="{ height: chartHeight, width: '100%' }"
  ></div>
</template>

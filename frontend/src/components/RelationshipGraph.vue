<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { init, use } from 'echarts/core'
import { GraphChart } from 'echarts/charts'
import { AriaComponent, TooltipComponent } from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'
import type { RelationGraph } from '../types/relationships'
use([GraphChart, AriaComponent, TooltipComponent, CanvasRenderer])
const props = defineProps<{ graph: RelationGraph; selected: string }>()
const emit = defineEmits<{ select: [id: string] }>()
const root = ref<HTMLDivElement>(),
  failed = ref(false)
let chart: ReturnType<typeof init> | undefined, observer: ResizeObserver | undefined
const colors: Record<string, string> = {
  contract: '#122238',
  party: '#2457D6',
  company: '#23715A',
  clause: '#2457D6',
  finding: '#946200',
}
const shown = computed(() => {
  const all = props.graph.nodes
  const selected = all.find((n) => n.id === props.selected)
  const neighbors = new Set(
    props.graph.edges
      .filter((e) => e.source === props.selected || e.target === props.selected)
      .flatMap((e) => [e.source, e.target]),
  )
  return [
    ...(selected ? [selected] : []),
    ...all.filter((n) => n !== selected && neighbors.has(n.id)),
    ...all.filter((n) => n !== selected && !neighbors.has(n.id)),
  ].slice(0, 18)
})
function render() {
  const ids = new Set(shown.value.map((n) => n.id))
  chart?.setOption(
    {
      animation: !matchMedia('(prefers-reduced-motion: reduce)').matches,
      aria: { enabled: true },
      tooltip: { renderMode: 'richText', confine: true },
      series: [
        {
          type: 'graph',
          layout: 'circular',
          roam: true,
          circular: { rotateLabel: false },
          data: shown.value.map((n) => ({
            id: n.id,
            name: n.label,
            value: n.status,
            symbolSize: n.id === props.selected ? 48 : 34,
            label: {
              show: true,
              position: 'bottom',
              color: '#16253B',
              fontSize: 12,
              formatter: n.label.length > 10 ? n.label.slice(0, 10) + '…' : n.label,
            },
            itemStyle: {
              color: n.risk_level === 'HIGH' ? '#B42332' : colors[n.kind] || '#53647A',
              borderWidth: n.id === props.selected ? 4 : 0,
              borderColor: '#a8bef3',
            },
          })),
          links: props.graph.edges
            .filter((e) => ids.has(e.source) && ids.has(e.target))
            .map((e) => ({
              ...e,
              value: e.label,
              lineStyle: {
                type: e.kind === 'NAME_MATCH' ? 'dashed' : 'solid',
                color: '#8c9eb6',
                curveness: 0.12,
              },
              label: { show: shown.value.length <= 8, formatter: e.label, fontSize: 11, color: '#53647A' },
            })),
          edgeSymbol: ['none', 'arrow'],
          edgeSymbolSize: 6,
          emphasis: { focus: 'adjacency' },
          left: 65,
          right: 65,
          top: 55,
          bottom: 80,
        },
      ],
    },
    true,
  )
}
onMounted(() => {
  try {
    chart = init(root.value!)
    chart.on('click', (params) => {
      if (params.dataType === 'node') emit('select', (params.data as { id: string }).id)
    })
    observer = new ResizeObserver(() => chart?.resize())
    observer.observe(root.value!)
    render()
  } catch {
    failed.value = true
  }
})
watch(() => [props.graph, props.selected], render, { deep: true })
onBeforeUnmount(() => {
  observer?.disconnect()
  chart?.dispose()
})
</script>
<template>
  <div class="relation-chart-wrap">
    <p v-if="failed" role="status">图谱暂不可用，可通过右侧列表查看全部信息。</p>
    <div
      v-show="!failed"
      ref="root"
      class="relation-chart"
      role="img"
      aria-label="关系图谱；下方及右侧提供等价文字与可操作列表"
    />
    <p>
      实线：原文或导入关系 · 虚线：名称匹配，待核验
      <span v-if="graph.nodes.length > 18">
        · 当前显示 18 / {{ graph.nodes.length }} 个节点，列表保留完整资料
      </span>
    </p>
  </div>
</template>
<style scoped>
.relation-chart-wrap {
  min-width: 0;
  background: #f5f7fa;
  border-radius: 8px;
}
.relation-chart {
  width: 100%;
  height: 370px;
}
p {
  padding: 0 16px 16px;
  color: #53647a;
  font-size: 12px;
  line-height: 1.7;
  margin: 0;
}
@media (max-width: 700px) {
  .relation-chart {
    height: 270px;
  }
}
</style>

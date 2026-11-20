<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import type { EChartsOption } from 'echarts'
import {
  Activity,
  AlertTriangle,
  BrainCircuit,
  Clock3,
  Cpu,
  Database,
  Maximize2,
  Minimize2,
  RefreshCw,
  ScanEye,
  ScanLine,
  Server,
  ShieldCheck,
  X,
  Zap,
} from 'lucide-vue-next'
import { api } from '../api/client'
import DashboardChart from '../components/DashboardChart.vue'
import ModelSwitcher from '../components/ModelSwitcher.vue'
import NotificationCenter from '../components/NotificationCenter.vue'
import { useAuthStore } from '../stores/auth'
import { useSystemStore } from '../stores/system'

interface LLMCallRecord {
  id: number
  provider: string
  model: string
  prompt_name: string
  duration: number
  token_usage: Record<string, number | boolean | null>
  status: string
  error_code: string | null
  created_at: string
}

const router = useRouter()
const auth = useAuthStore()
const system = useSystemStore()
const calls = ref<LLMCallRecord[]>([])
const loading = ref(false)
const logsAvailable = ref(true)
const lastUpdated = ref<Date | null>(null)
const currentTime = ref(new Date())
const leaving = ref(false)
const fullscreen = ref(Boolean(document.fullscreenElement))
let refreshTimer: ReturnType<typeof setInterval> | undefined
let clockTimer: ReturnType<typeof setInterval> | undefined

const taskNames: Record<string, string> = {
  contract_classification: '合同分类',
  element_extraction: '要素抽取',
  risk_analysis: '风险分析',
  clause_comparison: '条款比对',
  missing_clause: '缺失检测',
  review_summary: '审核总结',
  contract_chat: '合同问答',
  visual_compliance: '视觉复核',
}

function parseUtc(value: string) {
  if (!value) return new Date(0)
  return new Date(/[zZ]|[+-]\d\d:\d\d$/.test(value) ? value : `${value}Z`)
}

function tokenValue(call: LLMCallRecord, key: string) {
  const value = call.token_usage?.[key]
  return typeof value === 'number' && Number.isFinite(value) ? value : 0
}

function totalTokens(call: LLMCallRecord) {
  return (
    tokenValue(call, 'total_tokens') ||
    tokenValue(call, 'prompt_tokens') + tokenValue(call, 'completion_tokens')
  )
}

function compactNumber(value: number) {
  if (value >= 1_000_000) return `${(value / 1_000_000).toFixed(1)}M`
  if (value >= 10_000) return `${(value / 1_000).toFixed(1)}K`
  return Math.round(value).toLocaleString('zh-CN')
}

function localTime(value: string) {
  const date = parseUtc(value)
  return Number.isNaN(date.getTime())
    ? '时间未知'
    : new Intl.DateTimeFormat('zh-CN', {
        month: '2-digit',
        day: '2-digit',
        hour: '2-digit',
        minute: '2-digit',
        hour12: false,
      }).format(date)
}

async function load() {
  if (loading.value) return
  loading.value = true
  try {
    await system.refresh()
    if (auth.isAdmin) {
      try {
        calls.value = (await api.get<LLMCallRecord[]>('/system/llm-calls')).data
        logsAvailable.value = true
      } catch {
        logsAvailable.value = false
        calls.value = []
      }
    } else {
      logsAvailable.value = false
      calls.value = []
    }
    lastUpdated.value = new Date()
  } finally {
    loading.value = false
  }
}

function refreshWhenVisible() {
  if (!document.hidden) void load()
}

function syncFullscreen() {
  fullscreen.value = Boolean(document.fullscreenElement)
}

async function toggleFullscreen() {
  if (document.fullscreenElement) await document.exitFullscreen()
  else await document.documentElement.requestFullscreen()
}

async function exitDashboard() {
  if (leaving.value) return
  leaving.value = true
  if (document.fullscreenElement) await document.exitFullscreen()
  const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches
  await new Promise((resolve) => window.setTimeout(resolve, reducedMotion ? 20 : 460))
  await router.push('/overview')
}

const clockText = computed(() =>
  currentTime.value.toLocaleString('zh-CN', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: false,
  }),
)

const last24Hours = computed(() => {
  const threshold = Date.now() - 24 * 60 * 60 * 1000
  return calls.value.filter((call) => parseUtc(call.created_at).getTime() >= threshold)
})

const successfulCalls = computed(() => last24Hours.value.filter((call) => call.status === 'SUCCESS'))
const totalTokenCount = computed(() => last24Hours.value.reduce((sum, call) => sum + totalTokens(call), 0))
const averageDuration = computed(() => {
  if (!last24Hours.value.length) return 0
  return last24Hours.value.reduce((sum, call) => sum + Number(call.duration || 0), 0) / last24Hours.value.length
})
const successRate = computed(() =>
  last24Hours.value.length ? (successfulCalls.value.length / last24Hours.value.length) * 100 : 0,
)

const statusReady = (status?: string | null) =>
  ['UP', 'READY', 'CONNECTED', 'AVAILABLE'].includes(String(status || '').toUpperCase())

const services = computed(() => {
  const status = system.status
  if (!status) return []
  return [
    { name: '应用服务', detail: 'FastAPI', icon: Server, status: status.backend.status },
    {
      name: '业务数据库',
      detail: status.database.engine === 'sqlite' ? 'SQLite 开发模式' : 'MySQL 8',
      icon: Database,
      status: status.database.status,
    },
    {
      name: '语言模型',
      detail: status.llm.model || status.llm.provider || '未配置',
      icon: BrainCircuit,
      status: status.llm.status,
    },
    {
      name: 'OCR 引擎',
      detail: status.ocr.active || status.ocr.configured || '未启用',
      icon: ScanLine,
      status: status.ocr.status,
    },
    {
      name: '视觉检测',
      detail: status.vision.vlm === 'READY' ? 'OpenCV + VLM' : 'OpenCV 候选检测',
      icon: ScanEye,
      status: status.vision.status,
    },
  ]
})

const capabilityOption = computed<EChartsOption>(() => ({
  color: ['#38d8ff', '#765bff', '#ffbe38', '#42e0a8', '#ff5e91'],
  tooltip: { ...chartTooltip, trigger: 'item' },
  series: [
    {
      type: 'pie',
      radius: ['58%', '76%'],
      center: ['43%', '50%'],
      label: { show: false },
      itemStyle: { borderColor: '#04152c', borderWidth: 3 },
      data: services.value.map((item) => ({
        name: item.name,
        value: 1,
        itemStyle: statusReady(item.status) ? undefined : { color: '#34455f' },
      })),
    },
  ],
}))

const readyServices = computed(() => services.value.filter((item) => statusReady(item.status)).length)
const healthPercent = computed(() =>
  services.value.length ? Math.round((readyServices.value / services.value.length) * 100) : 0,
)
const systemConnected = computed(() => Boolean(system.status) && !system.error)

const kpis = computed(() => [
  {
    label: '24H 模型调用',
    value: compactNumber(last24Hours.value.length),
    hint: `${successfulCalls.value.length} 次成功`,
    icon: Activity,
    tone: 'cyan',
  },
  {
    label: '24H Token 用量',
    value: compactNumber(totalTokenCount.value),
    hint: logsAvailable.value ? '来源于调用日志' : '当前账号无日志权限',
    icon: Zap,
    tone: 'blue',
  },
  {
    label: '平均模型耗时',
    value: `${averageDuration.value.toFixed(2)}s`,
    hint: '最近24小时',
    icon: Clock3,
    tone: 'violet',
  },
  {
    label: '服务可用率',
    value: services.value.length ? `${healthPercent.value}%` : '同步中',
    hint: services.value.length ? `${readyServices.value}/${services.value.length} 项核心服务就绪` : '正在读取系统状态',
    icon: ShieldCheck,
    tone: 'green',
  },
])

const trendBuckets = computed(() => {
  const end = new Date()
  end.setMinutes(0, 0, 0)
  const start = new Date(end.getTime() - 22 * 60 * 60 * 1000)
  const buckets = Array.from({ length: 12 }, (_, index) => ({
    start: start.getTime() + index * 2 * 60 * 60 * 1000,
    calls: 0,
    tokens: 0,
  }))
  for (const call of last24Hours.value) {
    const index = Math.floor((parseUtc(call.created_at).getTime() - start.getTime()) / (2 * 60 * 60 * 1000))
    if (index >= 0 && index < buckets.length) {
      buckets[index].calls += 1
      buckets[index].tokens += totalTokens(call)
    }
  }
  return buckets.map((bucket) => ({
    ...bucket,
    label: new Date(bucket.start).toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' }),
  }))
})

const chartAxis = {
  axisLine: { lineStyle: { color: '#294662' } },
  axisTick: { show: false },
  axisLabel: { color: '#8ba8c5', fontSize: 10 },
}
const chartTooltip = {
  backgroundColor: '#0e263b',
  borderColor: '#31536f',
  textStyle: { color: '#dceeff' },
}

const trendOption = computed<EChartsOption>(() => ({
  color: ['#59dcff', '#7e8cff'],
  tooltip: { ...chartTooltip, trigger: 'axis' },
  legend: { right: 8, top: 0, textStyle: { color: '#9bb3cb', fontSize: 10 } },
  grid: { left: 42, right: 42, top: 38, bottom: 25 },
  xAxis: { type: 'category', data: trendBuckets.value.map((item) => item.label), ...chartAxis },
  yAxis: [
    {
      type: 'value',
      minInterval: 1,
      ...chartAxis,
      splitLine: { lineStyle: { color: '#19344d', type: 'dashed' } },
    },
    {
      type: 'value',
      ...chartAxis,
      splitLine: { show: false },
      axisLabel: { color: '#8ba8c5', fontSize: 10, formatter: (value: number) => compactNumber(value) },
    },
  ],
  series: [
    {
      name: '调用次数',
      type: 'line',
      smooth: 0.35,
      symbol: 'circle',
      symbolSize: 5,
      data: trendBuckets.value.map((item) => item.calls),
      lineStyle: { width: 2.2 },
      areaStyle: { color: '#29c9ff1f' },
    },
    {
      name: 'Token',
      type: 'line',
      yAxisIndex: 1,
      smooth: 0.35,
      symbol: 'none',
      data: trendBuckets.value.map((item) => item.tokens),
      lineStyle: { width: 1.8, type: 'dashed' },
    },
  ],
}))

const tokenComposition = computed(() => {
  const rows = [
    ['输入 Token', 'prompt_tokens'],
    ['输出 Token', 'completion_tokens'],
    ['思考 Token', 'reasoning_tokens'],
  ] as const
  return rows.map(([name, key]) => ({
    name,
    value: last24Hours.value.reduce((sum, call) => sum + tokenValue(call, key), 0),
  }))
})

const tokenOption = computed<EChartsOption>(() => ({
  color: ['#52d5ff', '#7d8cff', '#2dd4bf'],
  tooltip: { ...chartTooltip, trigger: 'item' },
  series: [
    {
      type: 'pie',
      radius: ['56%', '78%'],
      center: ['50%', '49%'],
      label: { show: false },
      itemStyle: { borderColor: '#0a1d31', borderWidth: 3, borderRadius: 4 },
      data: totalTokenCount.value
        ? tokenComposition.value
        : [{ name: '暂无 Token 数据', value: 1, itemStyle: { color: '#18384f' } }],
    },
  ],
}))

const taskUsage = computed(() => {
  const totals = new Map<string, number>()
  for (const call of last24Hours.value) {
    totals.set(call.prompt_name, (totals.get(call.prompt_name) || 0) + totalTokens(call))
  }
  return [...totals.entries()]
    .map(([name, value]) => ({ name: taskNames[name] || name, value }))
    .sort((a, b) => b.value - a.value)
    .slice(0, 6)
})

const alerts = computed(() => {
  const rows = last24Hours.value
    .filter((call) => call.status !== 'SUCCESS')
    .slice(0, 4)
    .map((call) => ({
      title: taskNames[call.prompt_name] || call.prompt_name,
      detail: call.error_code || call.status,
      time: localTime(call.created_at),
    }))
  if (system.error) {
    rows.unshift({ title: '系统状态获取失败', detail: system.error, time: '刚刚' })
  }
  return rows.slice(0, 4)
})

const capacityItems = computed(() => {
  const settings = system.status?.settings
  const context = system.status?.llm.capabilities?.context_length || 0
  return [
    { name: '模型上下文', value: context ? compactNumber(context) : '未报告' },
    { name: '条款分块', value: settings ? `${settings.chunk_size} 字符` : '读取中' },
    { name: '单文件上限', value: settings ? `${settings.max_upload_size_mb} MB` : '读取中' },
    { name: '图片批次', value: settings ? `${settings.max_image_upload_count} 页` : '读取中' },
  ]
})

onMounted(() => {
  void load()
  refreshTimer = setInterval(refreshWhenVisible, 60_000)
  clockTimer = setInterval(() => {
    currentTime.value = new Date()
  }, 1000)
  document.addEventListener('visibilitychange', refreshWhenVisible)
  document.addEventListener('fullscreenchange', syncFullscreen)
})
onBeforeUnmount(() => {
  if (refreshTimer) clearInterval(refreshTimer)
  if (clockTimer) clearInterval(clockTimer)
  document.removeEventListener('visibilitychange', refreshWhenVisible)
  document.removeEventListener('fullscreenchange', syncFullscreen)
})
</script>

<template>
  <div class="compute-dashboard" :class="{ 'is-leaving': leaving }">
    <div class="compute-space" aria-hidden="true">
      <i class="space-orbit orbit-one" />
      <i class="space-orbit orbit-two" />
      <i class="scan-beam" />
    </div>

    <header class="compute-topbar">
      <time class="screen-clock"><Clock3 :size="13" /> {{ clockText }}</time>
      <div class="screen-title-frame">
        <h1>算力资源与 Token 全维度监控大屏</h1>
      </div>
      <div class="screen-controls">
        <span class="screen-live" :class="{ warning: system.error }">
          <i />{{ systemConnected ? '实时监控' : '连接中' }}
        </span>
        <NotificationCenter dark />
        <button :aria-label="fullscreen ? '退出浏览器全屏' : '进入浏览器全屏'" @click="toggleFullscreen">
          <Minimize2 v-if="fullscreen" :size="15" />
          <Maximize2 v-else :size="15" />
        </button>
        <button class="screen-exit" aria-label="退出算力大屏" @click="exitDashboard">
          <X :size="15" /><span>退出大屏</span>
        </button>
      </div>
    </header>

    <main class="dashboard-matrix" aria-label="算力资源监控总览">
      <section class="screen-zone left-upper" style="--enter-index: 1">
        <article class="screen-panel node-panel">
          <header class="panel-title"><Server :size="15" /><h2>核心服务运行状态 TOP5</h2><i /></header>
          <div class="node-table table-head"><span>序号</span><span>服务节点</span><span>引擎 / 版本</span><span>节点状态</span></div>
          <div v-if="services.length" class="node-list">
            <div v-for="(item, index) in services" :key="item.name" class="node-table node-row">
              <b>{{ index + 1 }}</b>
              <span><component :is="item.icon" :size="13" />{{ item.name }}</span>
              <small>{{ item.detail }}</small>
              <em :class="statusReady(item.status) ? 'ready' : 'warning'">
                {{ statusReady(item.status) ? '运行中' : item.status || '未知' }}
              </em>
            </div>
          </div>
          <p v-else class="screen-empty">正在读取系统状态…</p>
        </article>

        <article class="screen-panel health-panel">
          <header class="panel-title"><ShieldCheck :size="15" /><h2>审核引擎健康状态</h2><i /></header>
          <div class="health-list">
            <div v-for="(item, index) in services.slice(1, 5)" :key="item.name" class="health-row">
              <div><b>{{ index + 1 }}</b><span>{{ item.name }}</span><strong>{{ statusReady(item.status) ? '可用' : item.status }}</strong></div>
              <i><span :class="{ warning: !statusReady(item.status) }" /></i>
            </div>
          </div>
        </article>
      </section>

      <section class="screen-zone center-upper" style="--enter-index: 2">
        <div class="screen-kpis" aria-label="核心指标">
          <article v-for="item in kpis" :key="item.label" :class="['screen-kpi', item.tone]">
            <span><component :is="item.icon" :size="19" /></span>
            <div><strong>{{ item.value }}</strong><small>{{ item.label }}</small></div>
          </article>
        </div>
        <article class="screen-panel trend-panel">
          <header class="panel-title">
            <Activity :size="15" /><h2>算力负载 &amp; Token 流量最近 24 小时趋势</h2><i />
            <span class="panel-source">真实调用日志</span>
          </header>
          <DashboardChart :option="trendOption" label="最近24小时模型调用次数和Token用量趋势" height="100%" />
          <p v-if="!last24Hours.length" class="chart-empty-note">近 24 小时暂无调用，保持零值基线</p>
        </article>
      </section>

      <section class="screen-zone right-upper" style="--enter-index: 3">
        <article class="screen-panel token-panel">
          <header class="panel-title"><Zap :size="15" /><h2>Token 类型占比</h2><i /></header>
          <div class="token-chart-wrap">
            <DashboardChart :option="tokenOption" label="输入、输出和思考Token占比" height="100%" />
            <div class="token-chart-center"><strong>{{ compactNumber(totalTokenCount) }}</strong><span>Tokens</span></div>
          </div>
          <div class="token-legend">
            <div v-for="(item, index) in tokenComposition" :key="item.name">
              <i :class="`tone-${index}`" /><span>{{ item.name }}</span><strong>{{ compactNumber(item.value) }}</strong>
            </div>
          </div>
        </article>

        <article class="screen-panel ranking-panel">
          <header class="panel-title"><BrainCircuit :size="15" /><h2>Token 消耗任务排行 TOP8</h2><i /></header>
          <div v-if="taskUsage.length" class="task-ranking">
            <div v-for="item in taskUsage" :key="item.name">
              <span>{{ item.name }}</span>
              <i><b :style="{ width: `${Math.max(8, Math.round((item.value / Math.max(taskUsage[0]?.value || 1, 1)) * 100))}%` }" /></i>
              <strong>{{ compactNumber(item.value) }}</strong>
            </div>
          </div>
          <div v-else class="screen-empty ranking-empty">模型调用后自动生成排行</div>
        </article>
      </section>

      <section class="screen-panel pool-panel" style="--enter-index: 4">
        <header class="panel-title"><Cpu :size="15" /><h2>审核资源池分布</h2><i /></header>
        <div class="pool-content">
          <div class="pool-chart">
            <DashboardChart :option="capabilityOption" label="审核能力资源池组成" height="100%" />
            <span><Cpu :size="19" /></span>
          </div>
          <div class="pool-legend">
            <div v-for="(item, index) in services" :key="item.name">
              <i :class="`pool-tone-${index}`" />
              <span>{{ item.name }}</span>
              <strong>{{ statusReady(item.status) ? '已就绪' : '待检查' }}</strong>
            </div>
          </div>
        </div>
      </section>

      <section class="screen-zone center-lower" style="--enter-index: 5">
        <article class="screen-panel alert-panel">
          <header class="panel-title"><AlertTriangle :size="15" /><h2>实时告警中心</h2><i /></header>
          <div v-if="alerts.length" class="alert-list">
            <div v-for="item in alerts.slice(0, 3)" :key="`${item.title}-${item.time}`" class="alert-row">
              <i /><div><strong>{{ item.title }}</strong><small>{{ item.detail }}</small></div><time>{{ item.time }}</time>
            </div>
          </div>
          <div v-else class="healthy-empty">
            <ShieldCheck :size="22" /><div><strong>当前无调用异常</strong><small>核心服务持续监测中</small></div>
          </div>
        </article>

        <article class="screen-panel efficiency-panel">
          <header class="panel-title"><Activity :size="15" /><h2>算力效率与资源配置</h2><i /></header>
          <div class="efficiency-grid">
            <div><strong>{{ last24Hours.length ? `${successRate.toFixed(1)}%` : '暂无' }}</strong><span>调用成功率</span></div>
            <div><strong>{{ averageDuration.toFixed(2) }}s</strong><span>平均模型耗时</span></div>
            <div><strong>{{ capacityItems[1]?.value }}</strong><span>条款分块</span></div>
            <div><strong>{{ capacityItems[2]?.value }}</strong><span>文件上限</span></div>
          </div>
        </article>
      </section>

      <section class="screen-panel model-panel" style="--enter-index: 6">
        <header class="panel-title"><BrainCircuit :size="15" /><h2>模型服务与调用监控</h2><i /></header>
        <div class="model-selection-row"><span>审核模型</span><ModelSwitcher compact screen /></div>
        <div class="model-grid">
          <div><span>模型服务</span><strong>{{ system.status?.llm.provider || '同步中' }}</strong><i /></div>
          <div><span>成功调用</span><strong>{{ successfulCalls.length }}</strong><i /></div>
          <div><span>异常调用</span><strong>{{ last24Hours.length - successfulCalls.length }}</strong><i /></div>
          <div><span>Token 总量</span><strong>{{ compactNumber(totalTokenCount) }}</strong><i /></div>
          <div><span>平均耗时</span><strong>{{ averageDuration.toFixed(2) }}s</strong><i /></div>
          <div><span>日志状态</span><strong>{{ logsAvailable ? '完整' : '受限' }}</strong><i /></div>
        </div>
      </section>
    </main>

    <button class="screen-refresh" :disabled="loading" aria-label="刷新大屏数据" @click="load">
      <RefreshCw :size="14" :class="{ spinning: loading }" />
      {{ lastUpdated ? `更新于 ${lastUpdated.toLocaleTimeString('zh-CN', { hour12: false })}` : '同步数据' }}
    </button>
  </div>
</template>

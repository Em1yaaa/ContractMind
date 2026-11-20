<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import type { EChartsOption } from 'echarts'
import {
  Activity,
  ArrowRight,
  CheckCircle2,
  Clock3,
  FileStack,
  Inbox,
  Maximize2,
  Minimize2,
  RefreshCw,
  RotateCcw,
  ShieldAlert,
  Sparkles,
  Timer,
  Users,
  X,
} from 'lucide-vue-next'
import { api } from '../api/client'
import DashboardChart from '../components/DashboardChart.vue'
import NotificationCenter from '../components/NotificationCenter.vue'
import { useAuthStore } from '../stores/auth'
import { contractTypes, workflowLabels } from '../utils/format'
import type { Contract, Statistics } from '../types'

const router = useRouter()
const auth = useAuthStore()
const stats = ref<Statistics>()
const recent = ref<Contract[]>([])
const loading = ref(false)
const lastUpdated = ref<Date | null>(null)
const currentTime = ref(new Date())
const leaving = ref(false)
const fullscreen = ref(Boolean(document.fullscreenElement))
const days = ref(7)
let refreshTimer: ReturnType<typeof setInterval> | undefined
let clockTimer: ReturnType<typeof setInterval> | undefined

async function load() {
  if (loading.value) return
  loading.value = true
  try {
    const [statistics, contracts] = await Promise.all([
      api.get<Statistics>('/dashboard/statistics', { params: { days: days.value } }),
      api.get<{ items: Contract[] }>('/contracts', { params: { page_size: 6 } }),
    ])
    stats.value = statistics.data
    recent.value = contracts.data.items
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
async function exitBoard() {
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

const boardTitle = computed(() =>
  auth.isReviewer ? '法务审核运营监控大屏' : '合同提交与流转监控大屏',
)

const kpis = computed(() => {
  const value = stats.value
  if (!value) return []
  if (auth.isReviewer) {
    return [
      { label: '今日已审', value: value.today_reviewed, unit: '份', icon: CheckCircle2, tone: 'green' },
      { label: '待我领取', value: value.pending_legal, unit: '份', icon: Inbox, tone: 'blue' },
      { label: '待复审', value: value.pending_rereview, unit: '份', icon: RotateCcw, tone: 'amber' },
      { label: '我审核中', value: value.my_reviewing, unit: '份', icon: Timer, tone: 'red' },
    ]
  }
  return [
    { label: '今日提交', value: value.today_uploaded, unit: '份', icon: FileStack, tone: 'blue' },
    { label: '待我协调', value: value.waiting_business, unit: '份', icon: RotateCcw, tone: 'amber' },
    { label: '审核通过', value: value.passed, unit: '份', icon: CheckCircle2, tone: 'green' },
    { label: '高风险合同', value: value.high_risk_contracts, unit: '份', icon: ShieldAlert, tone: 'red' },
  ]
})

const flow = computed(() => {
  const value = stats.value
  if (!value) return []
  const rows = [
    { key: 'PENDING_LEGAL', value: value.pending_legal },
    { key: 'IN_LEGAL_REVIEW', value: value.in_legal_review },
    { key: 'WAITING_BUSINESS', value: value.waiting_business },
    { key: 'PENDING_REREVIEW', value: value.pending_rereview },
    { key: 'PASSED', value: value.passed },
    { key: 'REJECTED', value: value.rejected },
  ]
  const max = Math.max(1, ...rows.map((row) => row.value))
  return rows.map((row) => ({
    ...row,
    label: workflowLabels[row.key] || row.key,
    width: Math.max(6, Math.round((row.value / max) * 100)),
  }))
})

const contractTotal = computed(() => stats.value?.total_contracts || 0)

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
  grid: { left: 40, right: 22, top: 36, bottom: 24 },
  xAxis: {
    type: 'category',
    data: stats.value?.trend.map((point) => point.date.slice(5)),
    boundaryGap: false,
    ...chartAxis,
  },
  yAxis: {
    type: 'value',
    minInterval: 1,
    ...chartAxis,
    splitLine: { lineStyle: { color: '#19344d', type: 'dashed' } },
  },
  series: [
    {
      name: auth.isReviewer ? '完成审核' : '提交合同',
      type: 'line',
      smooth: 0.35,
      symbol: 'circle',
      symbolSize: 5,
      data: stats.value?.trend.map((point) => (auth.isReviewer ? point.count : point.created)),
      lineStyle: { width: 2.2 },
      areaStyle: { color: '#29c9ff1f' },
    },
    {
      name: auth.isReviewer ? '提交合同' : '完成审核',
      type: 'line',
      smooth: 0.35,
      symbol: 'none',
      data: stats.value?.trend.map((point) => (auth.isReviewer ? point.created : point.count)),
      lineStyle: { width: 1.8, type: 'dashed' },
    },
  ],
}))

const riskOption = computed<EChartsOption>(() => {
  const levels = stats.value?.risk_levels || {}
  const total = (levels.HIGH || 0) + (levels.MEDIUM || 0) + (levels.LOW || 0)
  return {
    color: ['#ff6b81', '#ffc46b', '#3ee0b0'],
    tooltip: { ...chartTooltip, trigger: 'item' },
    series: [
      {
        type: 'pie',
        radius: ['58%', '80%'],
        center: ['50%', '50%'],
        label: { show: false },
        itemStyle: { borderColor: '#0a1d31', borderWidth: 3, borderRadius: 4 },
        data: total
          ? [
              { name: '高风险', value: levels.HIGH || 0 },
              { name: '中风险', value: levels.MEDIUM || 0 },
              { name: '低风险', value: levels.LOW || 0 },
            ]
          : [{ name: '暂无风险数据', value: 1, itemStyle: { color: '#18384f' } }],
      },
    ],
  }
})

const riskTotal = computed(() =>
  Object.values(stats.value?.risk_levels || {}).reduce((sum, value) => sum + value, 0),
)

const typeRows = computed(() => {
  const entries = Object.entries(stats.value?.contract_types || {})
    .map(([key, value]) => ({ name: contractTypes[key] || key, value }))
    .sort((left, right) => right.value - left.value)
    .slice(0, 6)
  const max = Math.max(1, ...entries.map((row) => row.value))
  return entries.map((row) => ({ ...row, width: Math.max(8, Math.round((row.value / max) * 100)) }))
})

const topRisks = computed(() =>
  Object.entries(stats.value?.top_risks || {}).slice(0, 8),
)
const topRiskMax = computed(() => Math.max(1, ...topRisks.value.map(([, value]) => value)))

const recentColumns = computed(() => (auth.isReviewer ? 6 : 6))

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
  <div class="compute-dashboard operations-board" :class="{ 'is-leaving': leaving }">
    <div class="compute-space" aria-hidden="true">
      <i class="space-orbit orbit-one" />
      <i class="space-orbit orbit-two" />
      <i class="scan-beam" />
    </div>

    <header class="compute-topbar">
      <time class="screen-clock"><Clock3 :size="13" /> {{ clockText }}</time>
      <div class="screen-title-frame">
        <h1>{{ boardTitle }}</h1>
      </div>
      <div class="screen-controls">
        <span class="screen-live"><i />实时刷新</span>
        <NotificationCenter dark />
        <button :aria-label="fullscreen ? '退出浏览器全屏' : '进入浏览器全屏'" @click="toggleFullscreen">
          <Minimize2 v-if="fullscreen" :size="15" />
          <Maximize2 v-else :size="15" />
        </button>
        <button class="screen-exit" aria-label="退出大屏" @click="exitBoard">
          <X :size="15" /><span>退出大屏</span>
        </button>
      </div>
    </header>

    <main class="dashboard-matrix" aria-label="合同运营监控总览">
      <section class="screen-zone left-upper" style="--enter-index: 1">
        <article class="screen-panel node-panel">
          <header class="panel-title"><Users :size="15" /><h2>合同流转状态</h2><i /></header>
          <div class="flow-list">
            <div v-for="row in flow" :key="row.key" class="flow-row">
              <span>{{ row.label }}</span>
              <i><b :style="{ width: `${row.width}%` }" :class="row.key.toLowerCase()" /></i>
              <strong>{{ row.value }}</strong>
            </div>
          </div>
          <p v-if="!flow.length" class="screen-empty">正在汇总流转数据…</p>
        </article>

        <article class="screen-panel health-panel">
          <header class="panel-title"><Activity :size="15" /><h2>今日速览</h2><i /></header>
          <div class="health-list">
            <div class="health-row">
              <div><b>01</b><span>{{ auth.isReviewer ? '今日已审' : '今日提交' }}</span>
                <strong>{{ auth.isReviewer ? stats?.today_reviewed ?? 0 : stats?.today_uploaded ?? 0 }} 份</strong></div>
              <i><span /></i>
            </div>
            <div class="health-row">
              <div><b>02</b><span>处理中合同</span><strong>{{ stats?.in_progress ?? 0 }} 份</strong></div>
              <i><span /></i>
            </div>
            <div class="health-row">
              <div><b>03</b><span>平均风险评分</span><strong>{{ stats?.average_risk_score ?? 0 }}</strong></div>
              <i><span /></i>
            </div>
            <div class="health-row">
              <div><b>04</b><span>累计识别风险</span><strong>{{ stats?.total_risks ?? 0 }} 项</strong></div>
              <i><span /></i>
            </div>
          </div>
        </article>
      </section>

      <section class="screen-zone center-upper" style="--enter-index: 2">
        <div class="screen-kpis" aria-label="核心指标">
          <article v-for="item in kpis" :key="item.label" :class="['screen-kpi', item.tone]">
            <span><component :is="item.icon" :size="19" /></span>
            <div><strong>{{ item.value }}</strong><small>{{ item.label }}（{{ item.unit }}）</small></div>
          </article>
        </div>
        <article class="screen-panel trend-panel">
          <header class="panel-title">
            <Activity :size="15" /><h2>{{ auth.isReviewer ? '审核完成与提交趋势' : '提交与完成趋势' }}</h2><i />
            <span class="panel-source">近 {{ days }} 天</span>
            <div class="board-switch">
              <button :class="{ active: days === 7 }" @click="days = 7; load()">7 天</button>
              <button :class="{ active: days === 30 }" @click="days = 30; load()">30 天</button>
            </div>
          </header>
          <DashboardChart :option="trendOption" label="合同提交与完成审核数量趋势" height="100%" />
        </article>
      </section>

      <section class="screen-zone right-upper" style="--enter-index: 3">
        <article class="screen-panel token-panel">
          <header class="panel-title"><ShieldAlert :size="15" /><h2>风险等级占比</h2><i /></header>
          <div class="token-chart-wrap">
            <DashboardChart :option="riskOption" label="高、中、低风险占比" height="100%" />
            <div class="token-chart-center"><strong>{{ riskTotal }}</strong><span>项风险</span></div>
          </div>
          <div class="token-legend">
            <div><i class="tone-0" /><span>高风险</span><strong>{{ stats?.risk_levels.HIGH || 0 }}</strong></div>
            <div><i class="tone-1" /><span>中风险</span><strong>{{ stats?.risk_levels.MEDIUM || 0 }}</strong></div>
            <div><i class="tone-2" /><span>低风险</span><strong>{{ stats?.risk_levels.LOW || 0 }}</strong></div>
          </div>
        </article>

        <article class="screen-panel ranking-panel">
          <header class="panel-title"><FileStack :size="15" /><h2>合同类型分布</h2><i /></header>
          <div v-if="typeRows.length" class="task-ranking">
            <div v-for="row in typeRows" :key="row.name">
              <span>{{ row.name }}</span>
              <i><b :style="{ width: `${row.width}%` }" /></i>
              <strong>{{ row.value }}</strong>
            </div>
          </div>
          <div v-else class="screen-empty ranking-empty">暂无合同数据</div>
        </article>
      </section>

      <section class="screen-panel pool-panel" style="--enter-index: 4">
        <header class="panel-title"><Sparkles :size="15" /><h2>高频风险 TOP 10</h2><i /></header>
        <div v-if="topRisks.length" class="risk-board-list">
          <div v-for="([name, count], index) in topRisks" :key="name" class="risk-board-row">
            <b>{{ String(index + 1).padStart(2, '0') }}</b>
            <span>{{ name }}</span>
            <i><em :style="{ width: `${Math.max(8, Math.round((count / topRiskMax) * 100))}%` }" /></i>
            <strong>{{ count }}</strong>
          </div>
        </div>
        <div v-else class="screen-empty ranking-empty">审核完成后自动汇总高频风险</div>
      </section>

      <section class="screen-zone center-lower" style="--enter-index: 5">
        <article class="screen-panel alert-panel">
          <header class="panel-title"><Clock3 :size="15" /><h2>{{ auth.isReviewer ? '最近待处理合同' : '我的最近合同' }}</h2><i /></header>
          <div v-if="recent.length" class="recent-board">
            <div v-for="row in recent.slice(0, recentColumns - 1)" :key="row.id" class="recent-row">
              <span class="recent-name">{{ row.name }}</span>
              <span class="recent-flow">{{ workflowLabels[row.workflow_status] || row.workflow_status }}</span>
              <strong :class="{ danger: row.risk_score > 60 }">{{ row.risk_score }}</strong>
              <button class="recent-link" :aria-label="`打开 ${row.name}`" @click="router.push(`/contracts/${row.id}`)">
                <ArrowRight :size="13" />
              </button>
            </div>
          </div>
          <div v-else class="healthy-empty">
            <FileStack :size="22" /><div><strong>暂无合同</strong><small>提交或领取合同后会显示在这里</small></div>
          </div>
        </article>

        <article class="screen-panel efficiency-panel">
          <header class="panel-title"><Timer :size="15" /><h2>核心指标</h2><i /></header>
          <div class="efficiency-grid">
            <div><strong>{{ contractTotal }}</strong><span>可见合同总数</span></div>
            <div><strong>{{ stats?.passed ?? 0 }}</strong><span>审核通过</span></div>
            <div><strong>{{ stats?.pending_legal ?? 0 }}</strong><span>待法务审核</span></div>
            <div><strong>{{ stats?.waiting_business ?? 0 }}</strong><span>待业务协调</span></div>
          </div>
        </article>
      </section>

        <article class="screen-panel model-panel">
          <header class="panel-title"><ArrowRight :size="15" /><h2>快捷入口</h2><i /></header>
          <div class="board-links">
            <button @click="router.push('/contracts')">合同管理</button>
            <button v-if="auth.isReviewer" @click="router.push('/pool')">共享审核池</button>
            <button v-if="auth.isBusiness" @click="router.push('/review')">提交合同</button>
            <button @click="router.push('/chat')">AI 合同助手</button>
          </div>
          <p class="board-foot">
            {{ lastUpdated ? `数据更新于 ${lastUpdated.toLocaleTimeString('zh-CN', { hour12: false })}` : '数据同步中' }}
          </p>
        </article>

    </main>

    <button class="screen-refresh" :disabled="loading" aria-label="刷新大屏数据" @click="load">
      <RefreshCw :size="14" :class="{ spinning: loading }" />
      {{ lastUpdated ? `更新于 ${lastUpdated.toLocaleTimeString('zh-CN', { hour12: false })}` : '同步数据' }}
    </button>
  </div>
</template>

<style scoped>
.operations-board .screen-panel {
  display: flex;
  flex-direction: column;
}
.flow-list,
.risk-board-list,
.recent-board {
  display: grid;
  gap: 9px;
  flex: 1 1 auto;
  min-height: 0;
  overflow-y: auto;
  padding: 9px clamp(9px, 0.8vw, 14px) 10px;
  align-content: start;
  scrollbar-width: thin;
}
.flow-list::-webkit-scrollbar,
.risk-board-list::-webkit-scrollbar,
.recent-board::-webkit-scrollbar {
  width: 5px;
}
.flow-list::-webkit-scrollbar-thumb,
.risk-board-list::-webkit-scrollbar-thumb,
.recent-board::-webkit-scrollbar-thumb {
  background: #1f4d6b;
  border-radius: 999px;
}
.flow-row,
.risk-board-row {
  display: grid;
  grid-template-columns: 96px minmax(0, 1fr) 42px;
  align-items: center;
  gap: 10px;
  font-size: 12px;
  color: #9bb3cb;
}
.flow-row i,
.risk-board-row i {
  display: block;
  height: 6px;
  border-radius: 999px;
  background: #122c42;
  overflow: hidden;
}
.flow-row i b,
.risk-board-row i em {
  display: block;
  height: 100%;
  border-radius: 999px;
  background: linear-gradient(90deg, #2ea8ff, #59dcff);
}
.flow-row i b.passed {
  background: linear-gradient(90deg, #22b07d, #3ee0b0);
}
.flow-row i b.waiting_business {
  background: linear-gradient(90deg, #d08a2a, #ffc46b);
}
.flow-row i b.rejected {
  background: linear-gradient(90deg, #b64050, #ff6b81);
}
.flow-row strong,
.risk-board-row strong {
  text-align: right;
  color: #e3f2ff;
  font-size: 13px;
}
.risk-board-row {
  grid-template-columns: 26px minmax(0, 1fr) minmax(70px, 1.1fr) 38px;
}
.risk-board-row b {
  color: #4f7b9c;
  font-size: 11px;
  letter-spacing: 1px;
}
.risk-board-row span {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.risk-board-row i em {
  background: linear-gradient(90deg, #ff8a5c, #ff6b81);
}
.recent-row {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 78px 42px 24px;
  gap: 8px;
  align-items: center;
  font-size: 12px;
  color: #9bb3cb;
  padding-bottom: 7px;
  border-bottom: 1px dashed #17334b;
}
.recent-row:last-child {
  border-bottom: none;
  padding-bottom: 0;
}
.recent-name {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  color: #dceeff;
}
.recent-flow {
  color: #6fa8cf;
  font-size: 11px;
}
.recent-row strong {
  color: #e3f2ff;
  text-align: right;
}
.recent-row strong.danger {
  color: #ff8094;
}
.recent-link {
  background: none;
  border: none;
  color: #59dcff;
  cursor: pointer;
  padding: 0;
  display: inline-flex;
}
.board-links {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 8px;
  padding: 10px clamp(9px, 0.8vw, 14px);
}
.board-links button {
  border: 1px solid #1c5a7e;
  background: linear-gradient(180deg, #0a3355cc, #061f38cc);
  color: #bfe6ff;
  border-radius: 4px;
  padding: 9px 8px;
  font-size: 12px;
  cursor: pointer;
  transition: border-color 0.15s ease, color 0.15s ease;
}
.board-links button:hover {
  border-color: #59dcff;
  color: #eaf9ff;
}
.board-foot {
  margin: auto 12px 10px;
  color: #5f8bab;
  font-size: 11px;
}
.board-switch {
  margin-left: auto;
  display: inline-flex;
  gap: 4px;
}
.board-switch button {
  border: 1px solid #24455f;
  background: transparent;
  color: #8ba8c5;
  border-radius: 999px;
  font-size: 10px;
  padding: 2px 9px;
  cursor: pointer;
}
.board-switch button.active {
  border-color: #59dcff;
  color: #59dcff;
}
@media (max-width: 760px) {
  .operations-board .dashboard-matrix {
    height: auto;
    grid-template-columns: 1fr;
    grid-template-rows: none;
    grid-template-areas: none;
    padding-bottom: 46px;
  }
  .operations-board .screen-zone,
  .operations-board .screen-panel {
    grid-area: auto;
  }
  .operations-board .center-lower {
    grid-template-columns: 1fr;
  }
  .operations-board .screen-panel {
    min-height: 190px;
  }
  .operations-board .trend-panel {
    min-height: 250px;
  }
  .operations-board .screen-kpis {
    grid-template-columns: 1fr 1fr;
  }
}
</style>

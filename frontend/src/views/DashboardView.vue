<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import {
  ArrowRight,
  ArrowUpRight,
  CheckCircle2,
  FilePlus2,
  Files,
  Inbox,
  RotateCcw,
  Send,
  ShieldAlert,
  Sparkles,
  Timer,
} from 'lucide-vue-next'
import type { EChartsOption } from 'echarts'
import { api } from '../api/client'
import { useAsyncState } from '../composables/useAsyncState'
import { useAuthStore } from '../stores/auth'
import { contractTypes, dateTime, workflowLabels } from '../utils/format'
import type { Contract, Statistics } from '../types'
import DashboardChart from '../components/DashboardChart.vue'
import StatePanel from '../components/StatePanel.vue'
import StatusBadge from '../components/StatusBadge.vue'
import SystemStatus from '../components/SystemStatus.vue'

const router = useRouter(),
  auth = useAuthStore(),
  { loading, error, execute } = useAsyncState()
const stats = ref<Statistics>(),
  recent = ref<Contract[]>([]),
  days = ref(7)

async function load() {
  await execute(async () => {
    const [a, b] = await Promise.all([
      api.get<Statistics>('/dashboard/statistics', { params: { days: days.value } }),
      api.get<{ items: Contract[] }>('/contracts', { params: { page_size: 6 } }),
    ])
    stats.value = a.data
    recent.value = b.data.items
  })
}

const primaryAction = computed(() => {
  if (auth.isReviewer) return { label: '去共享审核池', path: '/pool', icon: Inbox }
  if (auth.isBusiness) return { label: '提交合同', path: '/review', icon: FilePlus2 }
  return { label: '合同管理', path: '/contracts', icon: Files }
})

const metrics = computed(() => {
  const value = stats.value
  if (!value) return []
  if (auth.isReviewer) {
    return [
      {
        label: '今日已审',
        value: value.today_reviewed,
        unit: '份',
        hint: `累计提交 ${value.my_reviews} 份审核结论`,
        icon: CheckCircle2,
        tone: 'green',
      },
      {
        label: '待我领取',
        value: value.pending_legal,
        unit: '份',
        hint: '共享池中尚未领取',
        icon: Inbox,
        tone: 'blue',
      },
      {
        label: '待复审',
        value: value.pending_rereview,
        unit: '份',
        hint: '业务协商完成，等待法务确认',
        icon: RotateCcw,
        tone: 'amber',
      },
      {
        label: '我审核中',
        value: value.my_reviewing,
        unit: '份',
        hint: `全公司审核中 ${value.in_legal_review} 份`,
        icon: Timer,
        tone: 'red',
      },
    ]
  }
  if (auth.isBusiness) {
    return [
      {
        label: '今日提交',
        value: value.today_uploaded,
        unit: '份',
        hint: `累计 ${value.total_contracts} 份合同`,
        icon: Send,
        tone: 'blue',
      },
      {
        label: '待我协调',
        value: value.waiting_business,
        unit: '份',
        hint: '法务已退回，等待与对方沟通',
        icon: RotateCcw,
        tone: 'amber',
      },
      {
        label: '审核通过',
        value: value.passed,
        unit: '份',
        hint: '可进入签署、用印',
        icon: CheckCircle2,
        tone: 'green',
      },
      {
        label: '高风险合同',
        value: value.high_risk_contracts,
        unit: '份',
        hint: `平均风险评分 ${value.average_risk_score}`,
        icon: ShieldAlert,
        tone: 'red',
      },
    ]
  }
  return [
    {
      label: '合同总数',
      value: value.total_contracts,
      unit: '份',
      hint: `今日新增 ${value.today_uploaded} 份`,
      icon: Files,
      tone: 'blue',
    },
    {
      label: '待法务审核',
      value: value.pending_legal,
      unit: '份',
      hint: `审核中 ${value.in_legal_review} 份`,
      icon: Inbox,
      tone: 'amber',
    },
    {
      label: '待业务协调',
      value: value.waiting_business,
      unit: '份',
      hint: `待复审 ${value.pending_rereview} 份`,
      icon: RotateCcw,
      tone: 'red',
    },
    {
      label: '审核通过',
      value: value.passed,
      unit: '份',
      hint: `不予签署 ${value.rejected} 份`,
      icon: CheckCircle2,
      tone: 'green',
    },
  ]
})

const funnel = computed(() => {
  const value = stats.value
  if (!value) return []
  return [
    { key: 'PENDING_LEGAL', value: value.pending_legal },
    { key: 'IN_LEGAL_REVIEW', value: value.in_legal_review },
    { key: 'WAITING_BUSINESS', value: value.waiting_business },
    { key: 'PENDING_REREVIEW', value: value.pending_rereview },
    { key: 'PASSED', value: value.passed },
    { key: 'REJECTED', value: value.rejected },
  ].map((item) => ({ ...item, label: workflowLabels[item.key] || item.key }))
})

const trend = computed<EChartsOption>(() => ({
  color: ['#3165d7', '#4c9e87'],
  tooltip: { trigger: 'axis' },
  legend: { right: 0, top: 0, itemWidth: 10, itemHeight: 10, textStyle: { fontSize: 11 } },
  grid: { left: 35, right: 16, top: 34, bottom: 25 },
  xAxis: {
    type: 'category',
    data: stats.value?.trend.map((p) => p.date.slice(5)),
    boundaryGap: false,
    axisLine: { lineStyle: { color: '#e1e7ef' } },
    axisTick: { show: false },
    axisLabel: { color: '#728197', fontSize: 11 },
  },
  yAxis: {
    type: 'value',
    minInterval: 1,
    splitLine: { lineStyle: { color: '#edf1f6', type: 'dashed' } },
    axisLabel: { color: '#728197', fontSize: 11 },
  },
  series: [
    {
      name: '提交合同',
      type: 'line',
      data: stats.value?.trend.map((p) => p.created),
      smooth: 0.25,
      symbolSize: 5,
      lineStyle: { width: 2.5 },
      areaStyle: { color: '#edf3ff' },
    },
    {
      name: '完成审核',
      type: 'line',
      data: stats.value?.trend.map((p) => p.count),
      smooth: 0.25,
      symbolSize: 5,
      lineStyle: { width: 2.5 },
    },
  ],
}))

const riskChart = computed<EChartsOption>(() => ({
  color: ['#c84856', '#dca64b', '#4c9e87'],
  tooltip: { trigger: 'item' },
  series: [
    {
      type: 'pie',
      radius: ['62%', '80%'],
      center: ['50%', '50%'],
      avoidLabelOverlap: true,
      label: { show: false },
      itemStyle: { borderColor: '#fff', borderWidth: 4, borderRadius: 4 },
      data: [
        { name: '高风险', value: stats.value?.risk_levels.HIGH || 0 },
        { name: '中风险', value: stats.value?.risk_levels.MEDIUM || 0 },
        { name: '低风险', value: stats.value?.risk_levels.LOW || 0 },
      ],
    },
  ],
}))

const typeChart = computed<EChartsOption>(() => ({
  color: ['#7093cc'],
  grid: { left: 75, right: 40, top: 10, bottom: 20 },
  tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
  xAxis: { type: 'value', minInterval: 1, splitLine: { lineStyle: { color: '#edf1f6', type: 'dashed' } } },
  yAxis: {
    type: 'category',
    data: Object.keys(stats.value?.contract_types || {}).map((t) => contractTypes[t] || t),
    axisLine: { show: false },
    axisTick: { show: false },
    axisLabel: { fontSize: 11, color: '#53647a' },
  },
  series: [
    {
      type: 'bar',
      barWidth: 15,
      data: Object.values(stats.value?.contract_types || {}),
      itemStyle: { borderRadius: [0, 3, 3, 0] },
      label: { show: true, position: 'right', color: '#53647a', fontSize: 11 },
    },
  ],
}))

onMounted(load)
</script>

<template>
  <div class="dashboard-page">
    <div class="page-heading">
      <div>
        <h1>{{ auth.isReviewer ? '法务审核总览' : auth.isBusiness ? '我的合同总览' : '合同运营总览' }}</h1>
        <p>
          {{ auth.user?.display_name }}，欢迎回来。
          {{
            auth.isReviewer
              ? '今日审核进度、待领取与待复审一目了然。'
              : auth.isBusiness
                ? '查看提交进度、协商事项与审核结果。'
                : '全公司合同流转、风险分布与处理效率。'
          }}
        </p>
      </div>
      <el-button type="primary" size="large" @click="router.push(primaryAction.path)">
        <component :is="primaryAction.icon" :size="18" />
        {{ primaryAction.label }}
      </el-button>
    </div>

    <StatePanel :loading="loading && !stats" :error="error" @retry="load">
      <template v-if="stats">
        <div class="kpi-row">
          <section v-for="metric in metrics" :key="metric.label" class="kpi">
            <div class="kpi-title">
              {{ metric.label }}
              <span class="kpi-icon" :class="metric.tone"><component :is="metric.icon" :size="18" /></span>
            </div>
            <div class="kpi-value">
              {{ metric.value }}
              <small>{{ metric.unit }}</small>
            </div>
            <div class="kpi-hint">
              {{ metric.hint }}
              <ArrowUpRight :size="14" />
            </div>
          </section>
        </div>

        <section class="panel workflow-strip">
          <div class="section-heading">
            <div>
              <h3>合同流转</h3>
              <p>按当前流程状态统计{{ auth.isBusiness ? '本人提交的合同' : '可见范围内的合同' }}</p>
            </div>
            <router-link to="/contracts" class="text-link">
              查看合同
              <ArrowRight :size="14" />
            </router-link>
          </div>
          <div class="funnel">
            <button
              v-for="step in funnel"
              :key="step.key"
              class="funnel-step"
              @click="router.push({ path: '/contracts', query: { workflow: step.key } })"
            >
              <strong>{{ step.value }}</strong>
              <span>{{ step.label }}</span>
            </button>
          </div>
        </section>

        <div class="dashboard-charts">
          <section class="panel trend-panel">
            <div class="section-heading">
              <div>
                <h3>提交与完成趋势</h3>
                <p>按日期统计提交量与实际完成审核量</p>
              </div>
              <el-radio-group v-model="days" size="small" @change="load">
                <el-radio-button :value="7">近 7 天</el-radio-button>
                <el-radio-button :value="30">近 30 天</el-radio-button>
              </el-radio-group>
            </div>
            <DashboardChart :option="trend" label="每日提交与完成审核数量趋势" :height="225" />
            <div class="chart-legend">
              <span>
                本期提交
                <b>{{ stats.trend.reduce((sum, p) => sum + p.created, 0) }}</b>
                份
              </span>
              <span>
                本期完成
                <b>{{ stats.trend.reduce((sum, p) => sum + p.count, 0) }}</b>
                份
              </span>
              <span>
                处理中
                <b>{{ stats.in_progress }}</b>
                份
              </span>
            </div>
          </section>
          <section class="panel risk-distribution">
            <div class="section-heading">
              <h3>风险等级分布</h3>
              <span class="data-pill">{{ stats.total_risks }} 项</span>
            </div>
            <div v-if="stats.total_risks" class="donut-wrap">
              <DashboardChart :option="riskChart" label="当前审核版本的高、中、低风险数量" :height="200" />
              <div class="donut-center">
                <strong>{{ stats.total_risks }}</strong>
                <span>风险总数</span>
              </div>
            </div>
            <p v-else class="empty-inline">尚无风险数据，AI 预审完成后自动汇总。</p>
            <div class="risk-legend">
              <div>
                <i class="red" />
                <span>高风险</span>
                <b>{{ stats.risk_levels.HIGH || 0 }}</b>
              </div>
              <div>
                <i class="amber" />
                <span>中风险</span>
                <b>{{ stats.risk_levels.MEDIUM || 0 }}</b>
              </div>
              <div>
                <i class="green" />
                <span>低风险</span>
                <b>{{ stats.risk_levels.LOW || 0 }}</b>
              </div>
            </div>
          </section>
        </div>

        <div class="dashboard-lower">
          <section class="panel recent-panel">
            <div class="section-heading">
              <div>
                <h3>最近合同</h3>
                <p>最新提交与处理中的合同</p>
              </div>
              <router-link to="/contracts" class="text-link">
                查看全部
                <ArrowRight :size="14" />
              </router-link>
            </div>
            <StatePanel
              :empty="!recent.length"
              title="还没有合同"
              :description="
                auth.isBusiness ? '提交一份合同，法务会在审核池中处理。' : '当前没有可见的合同记录。'
              "
            >
              <template #action>
                <el-button v-if="auth.isBusiness" type="primary" @click="router.push('/review')">
                  提交合同
                </el-button>
              </template>
              <el-table
                :data="recent"
                @row-click="(row: Contract) => router.push(`/contracts/${row.id}`)"
                class="clickable-table"
              >
                <el-table-column label="合同名称" min-width="235">
                  <template #default="{ row }">
                    <div class="file-cell">
                      <span class="file-symbol">{{ row.file_type.toUpperCase() }}</span>
                      <div>
                        <strong>{{ row.name }}</strong>
                        <small>{{ dateTime(row.created_at) }} · V{{ row.version }}</small>
                      </div>
                    </div>
                  </template>
                </el-table-column>
                <el-table-column label="合同类型" min-width="95">
                  <template #default="{ row }">{{ contractTypes[row.contract_type] }}</template>
                </el-table-column>
                <el-table-column label="流程" min-width="120">
                  <template #default="{ row }"><StatusBadge :status="row.workflow_status" /></template>
                </el-table-column>
                <el-table-column label="风险评分" width="84">
                  <template #default="{ row }">
                    <span
                      v-if="row.status === 'COMPLETED'"
                      class="score-number"
                      :class="{ high: row.risk_score > 60 }"
                    >
                      {{ row.risk_score }}
                    </span>
                    <span v-else class="muted">—</span>
                  </template>
                </el-table-column>
                <el-table-column width="56">
                  <template #default="{ row }">
                    <el-button
                      text
                      aria-label="查看合同审核"
                      @click.stop="router.push(`/contracts/${row.id}`)"
                    >
                      <ArrowUpRight :size="17" />
                    </el-button>
                  </template>
                </el-table-column>
              </el-table>
            </StatePanel>
          </section>
          <section class="panel type-panel">
            <div class="section-heading"><h3>合同类型分布</h3></div>
            <DashboardChart
              v-if="recent.length"
              :option="typeChart"
              label="合同类型数量条形图"
              :height="245"
            />
            <div v-else class="empty-inline">暂无合同数据</div>
            <div class="chart-legend">
              <span v-for="(value, key) in stats.contract_types" :key="key">
                {{ contractTypes[key] }}
                <b>{{ value }}</b>
              </span>
            </div>
          </section>
        </div>

        <div class="dashboard-bottom">
          <SystemStatus v-if="auth.isAdmin" />
          <section class="panel top-risks">
            <div class="section-heading">
              <h3>高频风险 TOP 10</h3>
              <Sparkles :size="17" class="muted" />
            </div>
            <div v-for="(item, index) in Object.entries(stats.top_risks)" :key="item[0]" class="rank-row">
              <span class="rank-index">{{ String(index + 1).padStart(2, '0') }}</span>
              <span>{{ item[0] }}</span>
              <div class="rank-track">
                <i
                  :style="{ width: `${(item[1] / Math.max(...Object.values(stats.top_risks), 1)) * 100}%` }"
                />
              </div>
              <strong>{{ item[1] }}</strong>
            </div>
            <p v-if="!Object.keys(stats.top_risks).length" class="empty-inline">审核后自动汇总高频风险。</p>
          </section>
        </div>
      </template>
    </StatePanel>
  </div>
</template>

<style scoped>
.workflow-strip {
  margin-bottom: 18px;
}
.funnel {
  display: grid;
  grid-template-columns: repeat(6, minmax(0, 1fr));
  gap: 10px;
}
.funnel-step {
  border: 1px solid var(--line, #e1e7ef);
  border-radius: 10px;
  background: #fff;
  padding: 12px 10px;
  text-align: left;
  cursor: pointer;
  display: grid;
  gap: 2px;
  transition:
    border-color 0.15s ease,
    transform 0.15s ease;
}
.funnel-step:hover {
  border-color: #2457d6;
  transform: translateY(-1px);
}
.funnel-step strong {
  font-size: 1.35rem;
  color: #122238;
}
.funnel-step span {
  font-size: 0.78rem;
  color: #64748b;
}
@media (max-width: 1100px) {
  .funnel {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}
@media (max-width: 640px) {
  .funnel {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>

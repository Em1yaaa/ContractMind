<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import {
  ArrowUpRight,
  ArrowRight,
  Files,
  ShieldAlert,
  ListChecks,
  Timer,
  Plus,
  ScanLine,
  Sparkles,
} from 'lucide-vue-next'
import type { EChartsOption } from 'echarts'
import { api } from '../api/client'
import { useAsyncState } from '../composables/useAsyncState'
import { useAuthStore } from '../stores/auth'
import { contractTypes, dateTime } from '../utils/format'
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
      api.get<{ items: Contract[] }>('/contracts', { params: { page_size: 5 } }),
    ])
    stats.value = a.data
    recent.value = b.data.items
  })
}
const metrics = computed(() =>
  stats.value
    ? [
        {
          label: '合同总数',
          value: stats.value.total_contracts,
          unit: '份',
          hint: `本月已审核 ${stats.value.month_reviews} 份`,
          icon: Files,
          tone: 'blue',
        },
        {
          label: '已完成审核',
          value: stats.value.completed,
          unit: '份',
          hint: `今日完成 ${stats.value.today_reviews} 份`,
          icon: ListChecks,
          tone: 'green',
        },
        {
          label: '高风险合同',
          value: stats.value.high_risk_contracts,
          unit: '份',
          hint: '评分 > 60 · 优先处理',
          icon: ShieldAlert,
          tone: 'red',
        },
        {
          label: '累计识别风险',
          value: stats.value.total_risks,
          unit: '项',
          hint: `平均风险评分 ${stats.value.average_risk_score}`,
          icon: Timer,
          tone: 'amber',
        },
      ]
    : [],
)
const trend = computed<EChartsOption>(() => ({
  color: ['#3165d7'],
  tooltip: { trigger: 'axis' },
  grid: { left: 35, right: 16, top: 20, bottom: 25 },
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
      type: 'line',
      data: stats.value?.trend.map((p) => p.count),
      smooth: 0.25,
      symbolSize: 6,
      lineStyle: { width: 2.5 },
      areaStyle: { color: '#edf3ff' },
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
  grid: { left: 75, right: 35, top: 10, bottom: 20 },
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
        <span class="eyebrow">LEGAL OPERATIONS / OVERVIEW</span>
        <h1>合同审核总览</h1>
        <p>{{ auth.user?.display_name }}，欢迎回来。掌握审核进展，让风险有据可循。</p>
      </div>
      <el-button type="primary" size="large" @click="router.push('/review')">
        <Plus :size="18" />
        发起智能审核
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
        <section class="review-callout">
          <div class="callout-icon"><ScanLine :size="26" /></div>
          <div>
            <h3>从一份合同，开始智能审核</h3>
            <p>上传 Word、PDF 或扫描件，关联原文证据、企业标准与修改建议。</p>
          </div>
          <el-button @click="router.push('/review')">
            开始审核
            <ArrowRight :size="16" />
          </el-button>
        </section>
        <div class="dashboard-charts">
          <section class="panel trend-panel">
            <div class="section-heading">
              <div>
                <h3>审核趋势</h3>
                <p>按已完成审核日期统计</p>
              </div>
              <el-radio-group v-model="days" size="small" @change="load">
                <el-radio-button :value="7">近 7 天</el-radio-button>
                <el-radio-button :value="30">近 30 天</el-radio-button>
              </el-radio-group>
            </div>
            <DashboardChart :option="trend" label="每日完成合同审核数量趋势" :height="225" />
            <div class="chart-legend">
              <span>
                本期完成
                <b>{{ stats.trend.reduce((sum, p) => sum + p.count, 0) }}</b>
                份
              </span>
              <span>
                当前处理中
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
            <div class="donut-wrap">
              <DashboardChart :option="riskChart" label="当前审核版本的高、中、低风险数量" :height="200" />
              <div class="donut-center">
                <strong>{{ stats.total_risks }}</strong>
                <span>风险总数</span>
              </div>
            </div>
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
                <h3>最近审核</h3>
                <p>关注最新合同及待处理风险</p>
              </div>
              <router-link to="/contracts" class="text-link">
                查看全部
                <ArrowRight :size="14" />
              </router-link>
            </div>
            <StatePanel
              :empty="!recent.length"
              title="开始你的第一次合同审核"
              description="上传一份合同，或从合成示例中体验完整流程。"
            >
              <template #action>
                <el-button type="primary" @click="router.push('/review')">上传合同</el-button>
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
                        <small>{{ dateTime(row.created_at) }}</small>
                      </div>
                    </div>
                  </template>
                </el-table-column>
                <el-table-column label="合同类型" min-width="95">
                  <template #default="{ row }">{{ contractTypes[row.contract_type] }}</template>
                </el-table-column>
                <el-table-column label="状态" min-width="100">
                  <template #default="{ row }"><StatusBadge :status="row.status" /></template>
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
          <SystemStatus />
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

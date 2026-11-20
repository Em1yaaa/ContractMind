<script setup lang="ts">
import { computed, defineAsyncComponent, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ArrowLeft, Download, RefreshCw, ShieldCheck, ArrowRight, FileCheck2, Info } from 'lucide-vue-next'
import { ElMessage } from 'element-plus'
import type { EChartsOption } from 'echarts'
import { api, download, errorMessage } from '../api/client'
import type {
  ContractDetail,
  ContractElement,
  ContractRiskSuggestion,
  FocusTarget,
  ReviewTask,
  Risk,
  VisualFinding,
} from '../types'
import { contractTypes, dateTime } from '../utils/format'
import { useAuthStore } from '../stores/auth'
import StatePanel from '../components/StatePanel.vue'
import StatusBadge from '../components/StatusBadge.vue'
import RiskPanel from '../components/RiskPanel.vue'
import ElementTable from '../components/ElementTable.vue'
import ClauseComparison from '../components/ClauseComparison.vue'
import VisualFindings from '../components/VisualFindings.vue'
import ContractChat from '../components/ContractChat.vue'
import ContractViewer from '../components/ContractViewer.vue'
import ReviewProgress from '../components/ReviewProgress.vue'
import DashboardChart from '../components/DashboardChart.vue'
import WorkflowPanel from '../components/WorkflowPanel.vue'
import type { CitationTarget } from '../utils/chatCitations'
const RelationshipAnalysis = defineAsyncComponent(() => import('../components/RelationshipAnalysis.vue'))
const showRelationships = ref(false)
function locateRelationship(target: FocusTarget) {
  focus.value = target
  showRelationships.value = false
}
const route = useRoute(),
  router = useRouter(),
  auth = useAuthStore(),
  id = Number(route.params.id),
  detail = ref<ContractDetail>(),
  loading = ref(true),
  error = ref(''),
  tab = ref('overview'),
  focus = ref<FocusTarget | null>(null),
  question = ref(''),
  reviewing = ref(false),
  exporting = ref(false),
  history = ref<ReviewTask[]>([]),
  suggestions = ref<ContractRiskSuggestion[]>([]),
  version = ref<number | undefined>(
    Number.isSafeInteger(Number(route.query.version)) && Number(route.query.version) > 0
      ? Number(route.query.version)
      : undefined,
  ),
  showWarnings = ref(false)
let timeout: ReturnType<typeof setTimeout> | undefined,
  stopped = false
const active = computed(() => detail.value?.task && ['PENDING', 'RUNNING'].includes(detail.value.task.status))
const hasStageDetails = computed(() =>
  Boolean(Object.keys(detail.value?.task?.result_snapshot?.stage_results || {}).length),
)
const counts = computed(() => ({
  HIGH: detail.value?.risks.filter((r) => r.risk_level === 'HIGH').length || 0,
  MEDIUM: detail.value?.risks.filter((r) => r.risk_level === 'MEDIUM').length || 0,
  LOW: detail.value?.risks.filter((r) => r.risk_level === 'LOW').length || 0,
}))
const riskChart = computed<EChartsOption>(() => ({
  color: ['#c84856', '#dca64b', '#4c9e87'],
  tooltip: { trigger: 'item' },
  series: [
    {
      type: 'pie',
      radius: ['63%', '88%'],
      label: { show: false },
      itemStyle: { borderColor: '#fff', borderWidth: 3 },
      data: [
        { name: '高风险', value: counts.value.HIGH },
        { name: '中风险', value: counts.value.MEDIUM },
        { name: '低风险', value: counts.value.LOW },
      ],
    },
  ],
}))
const signingNames: Record<string, string> = {
  RECOMMENDED: '建议按流程提交签署复核',
  RECOMMENDED_AFTER_REVISION: '建议完成修订后签署',
  NOT_RECOMMENDED: '建议暂缓签署，优先修订',
}
async function load(silent = false) {
  if (stopped) return
  if (!silent) loading.value = true
  error.value = ''
  try {
    detail.value = (
      await api.get<ContractDetail>(`/contracts/${id}`, { params: { version: version.value } })
    ).data
    history.value = (await api.get<ReviewTask[]>(`/contracts/${id}/reviews`)).data
    await loadSuggestions()
    if (active.value) {
      clearTimeout(timeout)
      timeout = setTimeout(() => load(true), 1200)
    }
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    loading.value = false
  }
}
async function loadSuggestions() {
  try {
    suggestions.value = (
      await api.get<ContractRiskSuggestion[]>(`/contracts/${id}/risk-suggestions`)
    ).data
  } catch {
    suggestions.value = []
  }
}
function locateRisk(risk: Risk) {
  focus.value = {
    page: risk.page_number,
    bbox: risk.bbox,
    evidence: risk.evidence,
    clause: risk.clause_number,
  }
}
function locateElement(element: ContractElement) {
  focus.value = { page: element.page_number, bbox: element.bbox, evidence: element.source_text }
}
function locateClause(number: string) {
  const clause = detail.value?.clauses.find((c) => c.clause_number === number)
  focus.value = {
    page: clause?.page_start,
    bbox: clause?.bbox,
    clause: number,
    evidence: clause?.clause_text,
  }
}
async function locateChatCitation(target: CitationTarget) {
  if (target.reviewVersion !== detail.value?.review_version) {
    version.value = target.reviewVersion
    await load()
  }
  if (detail.value?.review_version !== target.reviewVersion) return
  const clause = detail.value.clauses.find((c) => c.id === target.clauseId)
  if (!clause) {
    ElMessage.warning('当前审核版本中未找到该引用条款，请核对原文。')
    return
  }
  focus.value = {
    clauseId: clause.id,
    page: clause.page_start,
    bbox: clause.bbox,
    clause: clause.clause_number,
    evidence: clause.clause_text,
  }
}
function locateVisual(finding: VisualFinding) {
  focus.value = { page: finding.page_number, bbox: finding.bbox, visualId: finding.id }
  tab.value = 'visual'
}
function ask(value: string) {
  question.value = value
  tab.value = 'chat'
}
async function review() {
  reviewing.value = true
  try {
    await api.post(`/contracts/${id}/${detail.value?.review_version ? 're-review' : 'review'}`)
    version.value = undefined
    await load(true)
  } catch (e) {
    ElMessage.error(errorMessage(e))
  } finally {
    reviewing.value = false
  }
}
function changeVersion() {
  version.value = version.value || undefined
  void load()
}
async function exportReport(format: string) {
  exporting.value = true
  try {
    await download(
      `/contracts/${id}/report/${format}${version.value ? `?version=${version.value}` : ''}`,
      `${detail.value?.name || '合同'}-审核报告-v${detail.value?.review_version}.${format}`,
    )
  } catch (e) {
    ElMessage.error(errorMessage(e))
  } finally {
    exporting.value = false
  }
}
onMounted(async () => {
  await load()
  const clauseId = Number(route.query.clauseId)
  if (Number.isSafeInteger(clauseId) && clauseId > 0 && detail.value) {
    await locateChatCitation({ clauseId, reviewVersion: version.value || detail.value.review_version })
  }
})
onBeforeUnmount(() => {
  stopped = true
  clearTimeout(timeout)
})
</script>
<template>
  <div class="contract-detail-page">
    <div class="detail-breadcrumb">
      <button @click="router.push('/contracts')">
        <ArrowLeft :size="15" />
        返回合同管理
      </button>
      <span>/</span>
      <span>审核工作台</span>
    </div>
    <StatePanel :loading="loading && !detail" :error="error" @retry="load()">
      <template v-if="detail">
        <div class="detail-heading">
          <div class="detail-title">
            <h1>{{ detail.name }}</h1>
            <div class="inline-meta">
              <StatusBadge :status="detail.workflow_status" />
              <StatusBadge :status="detail.status" />
              <span>{{ contractTypes[detail.contract_type] }}</span>
              <span>业务版本 V{{ detail.version }}</span>
              <span>{{ detail.file_type.toUpperCase() }}</span>
              <span>审核于 {{ dateTime(detail.reviewed_at) }}</span>
              <span class="tag-outline">
                {{ detail.task?.provider === 'mock' ? 'MOCK 演示' : detail.task?.model || '待审核' }}
              </span>
            </div>
          </div>
          <div class="page-actions">
            <el-select
              v-if="history.length"
              v-model="version"
              clearable
              placeholder="当前版本"
              aria-label="查看审核版本"
              class="version-select"
              @change="changeVersion"
            >
              <el-option
                v-for="task in history"
                :key="task.id"
                :value="task.review_version"
                :label="`v${task.review_version} · ${task.provider}`"
              />
            </el-select>
            <el-button
              v-if="auth.can('ADMIN', 'REVIEWER')"
              :disabled="!!active"
              :loading="reviewing"
              @click="review"
            >
              <RefreshCw :size="15" />
              {{ detail.review_version ? '重新 AI 预审' : '执行 AI 预审' }}
            </el-button>
            <el-dropdown @command="exportReport">
              <el-button type="primary" :loading="exporting" :disabled="!detail.task">
                <Download :size="15" />
                导出报告
              </el-button>
              <template #dropdown>
                <el-dropdown-menu>
                  <el-dropdown-item command="pdf">PDF 审核报告</el-dropdown-item>
                  <el-dropdown-item command="html">HTML 审核报告</el-dropdown-item>
                </el-dropdown-menu>
              </template>
            </el-dropdown>
          </div>
        </div>
        <div v-if="!detail.task && auth.isBusiness" class="surface-note">
          合同已提交。法务领取后会执行 AI 预审并给出审核意见，请留意流程状态。
        </div>
        <div v-if="detail.warnings.length" class="review-warning">
          <button @click="showWarnings = !showWarnings">
            <Info :size="16" />
            <span>{{ detail.warnings.length }} 条处理提示：{{ detail.warnings[0] }}</span>
            <span>{{ showWarnings ? '收起' : '展开' }}</span>
          </button>
          <ul v-if="showWarnings">
            <li v-for="warning in detail.warnings" :key="warning">{{ warning }}</li>
          </ul>
        </div>
        <WorkflowPanel :contract-id="id" :contract="detail" @changed="load(true)" />
        <div
          v-if="detail.task && (active || detail.task.status === 'FAILED' || hasStageDetails)"
          class="panel progress-panel"
        >
          <ReviewProgress :task="detail.task" />
        </div>
        <div class="review-workspace">
          <ContractViewer
            :contract-id="id"
            :pages="detail.pages"
            :clauses="detail.clauses"
            :visuals="detail.visual_findings"
            :focus="focus"
            :original-filename="detail.original_filename"
            @select-visual="locateVisual"
          />
          <section class="review-panel">
            <div class="review-panel-heading">
              <span>
                <ShieldCheck :size="18" />
                智能审核结果
              </span>
              <span class="tag-outline">v{{ detail.review_version }} · {{ detail.risks.length }} 项风险</span>
            </div>
            <el-tabs v-model="tab" class="review-tabs">
              <el-tab-pane label="审核概览" name="overview" />
              <el-tab-pane label="关键要素" name="elements" />
              <el-tab-pane label="风险条款" name="risks" />
              <el-tab-pane label="条款比对" name="comparisons" />
              <el-tab-pane label="印章签名" name="visual" />
              <el-tab-pane label="AI 助手" name="chat" />
            </el-tabs>
            <div class="review-panel-content" :class="{ chat: tab === 'chat' }">
              <div v-if="tab === 'overview'" class="overview-panel">
                <div class="overview-score">
                  <div class="score-gauge">
                    <DashboardChart :option="riskChart" label="当前合同风险等级分布" :height="130" />
                    <div>
                      <strong>{{ detail.status === 'COMPLETED' ? detail.risk_score : '—' }}</strong>
                      <span>综合风险评分</span>
                    </div>
                  </div>
                  <div>
                    <h3 :class="{ danger: detail.risk_score > 60 }">
                      {{
                        detail.status === 'COMPLETED'
                          ? `${detail.score_breakdown.grade || ''}风险 · 需人工复核`
                          : '正在形成审核结果'
                      }}
                    </h3>
                    <p>
                      评分越高，风险越严重
                      <br />
                      规则、缺失条款与签署异常综合计算
                    </p>
                  </div>
                </div>
                <div class="overview-counts">
                  <button @click="tab = 'risks'">
                    <b class="danger">{{ counts.HIGH }}</b>
                    <span>高风险</span>
                  </button>
                  <button @click="tab = 'risks'">
                    <b class="warning">{{ counts.MEDIUM }}</b>
                    <span>中风险</span>
                  </button>
                  <button @click="tab = 'risks'">
                    <b class="success">{{ counts.LOW }}</b>
                    <span>低风险</span>
                  </button>
                  <button @click="tab = 'comparisons'">
                    <b>{{ detail.missing_clauses.length }}</b>
                    <span>缺失条款</span>
                  </button>
                  <button @click="tab = 'visual'">
                    <b>{{ detail.visual_findings.filter((v) => v.status !== 'DETECTED').length }}</b>
                    <span>视觉待复核</span>
                  </button>
                </div>
                <section class="summary-section">
                  <h4>
                    <FileCheck2 :size="17" />
                    综合审核意见
                  </h4>
                  <p>{{ detail.summary.overall_assessment || '审核完成后将生成综合意见。' }}</p>
                  <div v-if="detail.summary.signing_recommendation" class="signing-advice">
                    {{
                      signingNames[detail.summary.signing_recommendation] ||
                      detail.summary.signing_recommendation
                    }}
                  </div>
                </section>
                <section v-if="detail.summary.top_issues?.length" class="summary-section">
                  <div class="section-heading">
                    <h4>优先关注</h4>
                    <el-button text type="primary" @click="tab = 'risks'">
                      查看风险
                      <ArrowRight :size="13" />
                    </el-button>
                  </div>
                  <ol class="priority-list">
                    <li v-for="(issue, index) in detail.summary.top_issues" :key="issue">
                      <span>{{ String(index + 1).padStart(2, '0') }}</span>
                      {{ issue }}
                    </li>
                  </ol>
                </section>
                <section class="summary-section">
                  <h4>下一步建议</h4>
                  <ul class="action-list">
                    <li v-for="action in detail.summary.priority_actions || []" :key="action">
                      {{ action }}
                    </li>
                  </ul>
                </section>
                <section class="summary-section">
                  <div class="section-heading">
                    <h4>关联风险辅助分析</h4>
                    <el-button type="primary" plain @click="showRelationships = true">
                      查看关联证据
                      <ArrowRight :size="14" />
                    </el-button>
                  </div>
                  <p class="muted">核对企业关系与跨条款线索，按需查看图谱，不改变当前评分。</p>
                </section>
                <el-collapse class="score-details">
                  <el-collapse-item title="查看确定性评分明细" name="score">
                    <div
                      v-for="point in [
                        ...(detail.score_breakdown.risks || []),
                        ...(detail.score_breakdown.missing_clauses || []),
                        ...(detail.score_breakdown.visual || []),
                      ]"
                      :key="point.name"
                      class="score-point"
                    >
                      <span>{{ point.name }}</span>
                      <b>+{{ point.points }}</b>
                    </div>
                    <p class="muted">
                      去重基础风险分 {{ detail.score_breakdown.base_score ?? 0 }}；同条款最高
                      {{ detail.score_breakdown.clause_cap ?? 20 }} 分；含缺失项和视觉复核项后为
                      {{ detail.score_breakdown.raw_total ?? 0 }} 分，常规上限
                      {{ detail.score_breakdown.cap ?? 95 }} 分。
                    </p>
                  </el-collapse-item>
                  <el-collapse-item title="合同分类依据" name="classification">
                    <p>{{ detail.classification.reason }}</p>
                    <p class="muted">
                      证据：{{ detail.classification.evidence || '暂无' }} · 置信度
                      {{ Math.round((detail.classification.confidence || 0) * 100) }}%
                    </p>
                  </el-collapse-item>
                </el-collapse>
                <p class="review-disclaimer">
                  本系统生成内容仅用于辅助合同审核，不构成正式法律意见，最终审核结果应由专业法务人员确认。
                </p>
              </div>
              <ElementTable
                v-else-if="tab === 'elements'"
                :elements="detail.elements"
                @locate="locateElement"
              />
              <RiskPanel
                v-else-if="tab === 'risks'"
                :risks="detail.risks"
                :contract-id="id"
                :suggestions="suggestions"
                :can-review="auth.can('ADMIN', 'REVIEWER')"
                @locate="locateRisk"
                @ask="ask"
                @suggestions-changed="loadSuggestions"
              />
              <ClauseComparison
                v-else-if="tab === 'comparisons'"
                :comparisons="detail.clause_comparisons"
                :missing="detail.missing_clauses"
                @locate="locateClause"
              />
              <VisualFindings
                v-else-if="tab === 'visual'"
                :findings="detail.visual_findings"
                @locate="locateVisual"
              />
              <ContractChat
                v-else-if="tab === 'chat'"
                :contract-id="id"
                :review-version="detail.review_version"
                :clauses="detail.clauses"
                :logical-pages="detail.pages.some((p) => p.extraction_method === 'DOCX_LOGICAL')"
                :initial-question="question"
                @locate="locateChatCitation"
              />
            </div>
          </section>
        </div>
        <el-drawer
          v-model="showRelationships"
          title="关联证据工作区"
          size="min(1080px, 100vw)"
          destroy-on-close
        >
          <RelationshipAnalysis
            v-if="showRelationships"
            :contract-id="id"
            :version="detail.review_version"
            @locate="locateRelationship"
          />
        </el-drawer>
      </template>
    </StatePanel>
  </div>
</template>

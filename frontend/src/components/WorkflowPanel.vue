<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import {
  ArrowRightLeft,
  CheckCircle2,
  ClipboardCheck,
  Clock3,
  Download,
  FilePlus2,
  FileText,
  History,
  Inbox,
  Lightbulb,
  Lock,
  MessageSquareReply,
  Paperclip,
  Send,
  Upload,
  UserRound,
} from 'lucide-vue-next'
import { ElMessage, ElMessageBox } from 'element-plus'
import { api, download, errorMessage } from '../api/client'
import type {
  BusinessDecision,
  Contract,
  ContractAttachmentRow,
  ReviewConclusion,
  WorkflowState,
} from '../types'
import { conclusionLabels, dateTime, responseLabels, sizeLabel } from '../utils/format'
import StatusBadge from './StatusBadge.vue'

const props = defineProps<{ contractId: number; contract?: Contract }>()
const emit = defineEmits<{ changed: [] }>()
const state = ref<WorkflowState>()
const attachments = ref<ContractAttachmentRow[]>([])
const loading = ref(true)
const error = ref('')
const busy = ref('')

const reviewDialog = ref(false)
const reviewForm = ref<{ conclusion: ReviewConclusion; opinion: string; internal_note: string }>({
  conclusion: 'PASS',
  opinion: '',
  internal_note: '',
})
const revisionDialog = ref(false)
const revisionFile = ref<File | null>(null)
const revisionNote = ref('')
const responseDialog = ref(false)
const responseForm = ref<{ decision: BusinessDecision; comment: string }>({
  decision: 'AGREED',
  comment: '',
})
const responseFile = ref<File | null>(null)
const versionFile = ref<File | null>(null)
const versionNote = ref('')
const attachmentFile = ref<File | null>(null)
const attachmentNote = ref('')

const contract = computed(() => state.value?.contract || props.contract)
const permissions = computed(() => state.value?.permissions)
const currentVersion = computed(() => contract.value?.version || 1)
const openReview = computed(() => state.value?.open_review || null)
const conclusionOptions = Object.entries(conclusionLabels).map(([value, label]) => ({ value, label }))
const responseOptions = Object.entries(responseLabels).map(([value, label]) => ({ value, label }))

type TimelineItem = {
  key: string
  at: string
  kindLabel: string
  title: string
  label: string
  description: string
  actor: string
  version: number
  internal?: string
  tone: string
  latest?: boolean
}

const timelineItems = computed<TimelineItem[]>(() => {
  const items: TimelineItem[] = []
  for (const review of state.value?.reviews || []) {
    const conclusion = review.status === 'CLAIMED' ? '审核中' : review.conclusion_label || '待提交'
    items.push({
      key: `review-${review.id}`,
      at: review.submitted_at || review.claimed_at || '',
      kindLabel: '法务审核',
      title: `第 ${review.review_round} 轮审核`,
      label: conclusion,
      description: review.opinion || '尚未提交审核意见',
      actor: review.reviewer_name || '未命名审核员',
      version: review.contract_version,
      internal: review.internal_note,
      tone:
        review.conclusion === 'PASS'
          ? 'success'
          : review.conclusion === 'REJECT'
            ? 'danger'
            : review.conclusion === 'REVISE' || review.conclusion === 'SUPPLEMENT'
              ? 'warning'
              : 'info',
    })
  }
  for (const response of state.value?.responses || []) {
    items.push({
      key: `response-${response.id}`,
      at: response.created_at || '',
      kindLabel: '业务协商',
      title: response.decision_label,
      label: '业务反馈',
      description: response.comment || '未填写说明',
      actor: response.responded_by_name || '业务经办人',
      version: response.contract_version,
      tone: 'info',
    })
  }
  return items
    .sort((a, b) => String(b.at).localeCompare(String(a.at)))
    .map((item, index) => ({ ...item, latest: index === 0 }))
})

async function load() {
  loading.value = true
  error.value = ''
  try {
    state.value = (await api.get<WorkflowState>(`/contracts/${props.contractId}/workflow`)).data
    attachments.value = (await api.get<ContractAttachmentRow[]>(`/contracts/${props.contractId}/attachments`)).data
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    loading.value = false
  }
}
async function act(path: string, payload?: unknown) {
  busy.value = path
  try {
    await api.post(`/contracts/${props.contractId}/${path}`, payload)
    await load()
    emit('changed')
  } catch (e) {
    ElMessage.error(errorMessage(e))
  } finally {
    busy.value = ''
  }
}
async function regenerateSuggestions() {
  busy.value = 'risk-suggestions/generate'
  try {
    const { data } = await api.post<{ created: number; matched: number }>(
      `/contracts/${props.contractId}/risk-suggestions/generate`,
    )
    ElMessage.success(`已生成 ${data.created} 条建议，其中企业建议匹配 ${data.matched} 条`)
    emit('changed')
  } catch (e) {
    ElMessage.error(errorMessage(e))
  } finally {
    busy.value = ''
  }
}
async function claim() {
  const continuing = Boolean(contract.value?.claimed_by_id)
  await act('claim')
  ElMessage.success(continuing ? '已继续复审，AI 预审已启动' : '已领取，合同进入你的审核任务')
}
async function release() {
  try {
    await ElMessageBox.confirm('释放后其他审核员可以领取该合同。', '释放审核', { type: 'warning' })
  } catch {
    return
  }
  await act('release')
  ElMessage.success('已释放')
}
function openReviewSubmit() {
  reviewForm.value = { conclusion: 'PASS', opinion: '', internal_note: openReview.value?.internal_note || '' }
  reviewDialog.value = true
}
async function submitReview() {
  if (!openReview.value) return
  if (!reviewForm.value.opinion.trim()) {
    ElMessage.warning('请填写审核意见')
    return
  }
  await act(`legal-reviews/${openReview.value.id}/submit`, reviewForm.value)
  reviewDialog.value = false
  ElMessage.success(
    reviewForm.value.conclusion === 'PASS' || reviewForm.value.conclusion === 'REJECT'
      ? '审核结论已提交，流程结束'
      : '已退回业务经办人协调',
  )
}
function openRevision() {
  revisionFile.value = null
  revisionNote.value = ''
  revisionDialog.value = true
}
async function uploadRevision() {
  if (!revisionFile.value) {
    ElMessage.warning('请选择修订稿文件')
    return
  }
  const data = new FormData()
  data.append('file', revisionFile.value)
  data.append('note', revisionNote.value)
  busy.value = 'legal-revision'
  try {
    await api.post(`/contracts/${props.contractId}/legal-revision`, data)
    revisionDialog.value = false
    await load()
    emit('changed')
    ElMessage.success('法务修订稿已上传，提交结论后会退回业务协调')
  } catch (e) {
    ElMessage.error(errorMessage(e))
  } finally {
    busy.value = ''
  }
}
function openResponse(decision: BusinessDecision) {
  responseForm.value = { decision, comment: '' }
  responseFile.value = null
  responseDialog.value = true
}
async function submitResponse() {
  const data = new FormData()
  data.append('decision', responseForm.value.decision)
  data.append('comment', responseForm.value.comment)
  if (responseForm.value.decision === 'UPLOADED') {
    if (!responseFile.value) {
      ElMessage.warning('请上传对方返回的合同版本')
      return
    }
    data.append('file', responseFile.value)
    data.append('change_note', responseForm.value.comment || '对方返回的修改版本')
  }
  busy.value = 'business-response'
  try {
    await api.post(`/contracts/${props.contractId}/business-response`, data)
    responseDialog.value = false
    await load()
    emit('changed')
    ElMessage.success('协商结果已提交')
  } catch (e) {
    ElMessage.error(errorMessage(e))
  } finally {
    busy.value = ''
  }
}
async function uploadVersion() {
  if (!versionFile.value) {
    ElMessage.warning('请选择新版本文件')
    return
  }
  const data = new FormData()
  data.append('file', versionFile.value)
  data.append('change_note', versionNote.value)
  busy.value = 'versions'
  try {
    await api.post(`/contracts/${props.contractId}/versions`, data)
    versionFile.value = null
    versionNote.value = ''
    await load()
    emit('changed')
    ElMessage.success('新版本已上传，等待法务继续复审')
  } catch (e) {
    ElMessage.error(errorMessage(e))
  } finally {
    busy.value = ''
  }
}
async function uploadAttachment() {
  if (!attachmentFile.value) {
    ElMessage.warning('请选择附件文件')
    return
  }
  const data = new FormData()
  data.append('file', attachmentFile.value)
  data.append('note', attachmentNote.value)
  busy.value = 'attachments'
  try {
    await api.post(`/contracts/${props.contractId}/attachments`, data)
    attachmentFile.value = null
    attachmentNote.value = ''
    await load()
    ElMessage.success('附件已补充')
  } catch (e) {
    ElMessage.error(errorMessage(e))
  } finally {
    busy.value = ''
  }
}
function pickFile(event: Event, target: 'version' | 'attachment' | 'revision' | 'response') {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0] || null
  if (target === 'version') versionFile.value = file
  else if (target === 'attachment') attachmentFile.value = file
  else if (target === 'revision') revisionFile.value = file
  else responseFile.value = file
}
async function downloadVersion(versionNo: number) {
  try {
    await download(`/contracts/${props.contractId}/versions/${versionNo}/file`, `contract-v${versionNo}`)
  } catch (e) {
    ElMessage.error(errorMessage(e))
  }
}
async function downloadAttachment(row: ContractAttachmentRow) {
  try {
    await download(`/contracts/${props.contractId}/attachments/${row.id}/file`, row.original_filename)
  } catch (e) {
    ElMessage.error(errorMessage(e))
  }
}
onMounted(load)
defineExpose({ load })
</script>

<template>
  <section class="panel workflow-panel">
    <header class="workflow-hero">
      <div class="hero-copy">
        <span class="hero-kicker">审核流程</span>
        <h2>流程与审核记录</h2>
        <p class="hero-sub">从业务提交到法务结论，当前版本、审核轮次和协商反馈集中在这里。</p>
        <div class="hero-meta">
          <span><FileText :size="14" /> V{{ currentVersion }} 业务版本</span>
          <span><History :size="14" /> AI 结果 v{{ contract?.review_version || 0 }}</span>
          <span v-if="contract?.owner_name"><UserRound :size="14" /> {{ contract.owner_name }} 提交</span>
          <span v-if="contract?.claimed_by_name" class="is-owner">
            <UserRound :size="14" /> {{ contract.claimed_by_name }} 跟进
          </span>
        </div>
      </div>
      <div class="hero-status">
        <span>当前阶段</span>
        <StatusBadge v-if="contract" :status="contract.workflow_status" />
      </div>
    </header>

    <div v-if="error" class="error-text">{{ error }}</div>
    <el-skeleton v-else-if="loading && !state" :rows="4" animated />

    <template v-else>
      <div class="workflow-actions" aria-label="流程操作">
        <div class="action-group">
          <el-button
            v-if="permissions?.can_claim && !contract?.claimed_by_id"
            type="primary"
            :loading="busy === 'claim'"
            @click="claim"
          >
            <Inbox :size="15" /> 领取合同
          </el-button>
          <el-button
            v-else-if="permissions?.can_claim && contract?.claimed_by_id"
            type="primary"
            :loading="busy === 'claim'"
            @click="claim"
          >
            <CheckCircle2 :size="15" /> 继续复审
          </el-button>
          <el-button v-if="permissions?.can_submit_review && openReview" type="primary" @click="openReviewSubmit">
            <Send :size="15" /> 提交审核结论
          </el-button>
          <el-button v-if="contract?.claimed_by_id && permissions?.can_claim" text @click="release">释放</el-button>
        </div>
        <div class="action-group">
          <el-button
            v-if="permissions?.can_submit_review || permissions?.can_upload_revision"
            :loading="busy === 'risk-suggestions/generate'"
            @click="regenerateSuggestions"
          >
            <Lightbulb :size="15" /> 重新生成建议
          </el-button>
          <el-button v-if="permissions?.can_upload_revision" @click="openRevision">
            <FilePlus2 :size="15" /> 上传法务修订稿
          </el-button>
          <el-button v-if="permissions?.can_business_respond" @click="openResponse('AGREED')">
            <ClipboardCheck :size="15" /> 协商一致
          </el-button>
          <el-button v-if="permissions?.can_business_respond" type="primary" @click="openResponse('UPLOADED')">
            <Upload :size="15" /> 上传对方版本
          </el-button>
          <el-button v-if="permissions?.can_business_respond" @click="openResponse('NEED_MORE')">
            <MessageSquareReply :size="15" /> 仍需修改
          </el-button>
        </div>
      </div>

      <div class="workflow-body">
        <section class="timeline-panel">
          <div class="section-head">
            <div>
              <h3>审核与协商记录</h3>
              <p>按时间倒序排列，最新动作在最上方。</p>
            </div>
            <span class="count-pill">{{ timelineItems.length }} 条记录</span>
          </div>

          <p v-if="!timelineItems.length" class="empty-state">
            尚无审核或协商记录。领取合同并启动 AI 预审后，这里会记录每一轮处理。
          </p>
          <ol v-else class="flow-timeline">
            <li v-for="item in timelineItems" :key="item.key" class="flow-item" :class="item.tone">
              <span class="flow-node" aria-hidden="true">
                <CheckCircle2 v-if="item.tone === 'success'" :size="14" />
                <Clock3 v-else :size="13" />
              </span>
              <article class="flow-card">
                <div class="flow-top">
                  <div class="flow-title">
                    <span class="flow-kind">{{ item.kindLabel }}</span>
                    <strong>{{ item.title }}</strong>
                  </div>
                  <span class="flow-status" :class="item.tone">{{ item.label }}</span>
                </div>
                <p class="flow-desc">{{ item.description }}</p>
                <p v-if="item.internal" class="flow-internal">
                  <Lock :size="13" /> 内部备注：{{ item.internal }}
                </p>
                <div class="flow-meta">
                  <span>V{{ item.version }}</span>
                  <span>{{ item.actor }}</span>
                  <span>{{ item.at ? dateTime(item.at) : '时间未记录' }}</span>
                  <span v-if="item.latest" class="latest-pill">最新</span>
                </div>
              </article>
            </li>
          </ol>
        </section>

        <aside class="side-stack">
          <section class="side-card">
            <div class="section-head compact">
              <div>
                <h3>合同版本</h3>
                <p>每次提交独立留痕，当前版本高亮。</p>
              </div>
              <span class="count-pill">{{ state?.versions.length || 0 }}</span>
            </div>
            <ul class="version-list">
              <li v-for="version in state?.versions || []" :key="version.id" :class="{ current: version.is_current }">
                <div class="version-mark">V{{ version.version_no }}</div>
                <div class="version-info">
                  <strong>{{ version.original_filename }}</strong>
                  <span>
                    {{ version.origin_label }} · {{ sizeLabel(version.file_size) }} · {{ version.uploaded_by_name }}
                  </span>
                  <small>{{ version.change_note || '未填写修改说明' }}</small>
                </div>
                <el-button text aria-label="下载历史版本" @click="downloadVersion(version.version_no)">
                  <Download :size="16" />
                </el-button>
              </li>
            </ul>

            <details v-if="permissions?.can_upload_version" class="upload-drawer">
              <summary>上传新版本</summary>
              <div class="attachment-form">
                <input type="file" aria-label="选择新版本文件" @change="pickFile($event, 'version')" />
                <el-input v-model="versionNote" placeholder="修改说明" maxlength="255" />
                <el-button :loading="busy === 'versions'" @click="uploadVersion">
                  <Upload :size="15" /> 上传并等待复审
                </el-button>
              </div>
            </details>
          </section>

          <section class="side-card">
            <div class="section-head compact">
              <div>
                <h3>补充材料</h3>
                <p>与合同相关的附件和说明。</p>
              </div>
              <span class="count-pill">{{ attachments.length }}</span>
            </div>
            <ul v-if="attachments.length" class="attachment-list">
              <li v-for="row in attachments" :key="row.id">
                <Paperclip :size="14" />
                <div>
                  <strong>{{ row.original_filename }}</strong>
                  <span>{{ sizeLabel(row.file_size) }} · {{ row.note || '无备注' }}</span>
                </div>
                <el-button text aria-label="下载附件" @click="downloadAttachment(row)">
                  <Download :size="15" />
                </el-button>
              </li>
            </ul>
            <p v-else class="muted small-empty">暂无补充材料。</p>
            <details v-if="permissions?.can_upload_attachment" class="upload-drawer">
              <summary>添加补充材料</summary>
              <div class="attachment-form">
                <input type="file" aria-label="选择补充材料" @change="pickFile($event, 'attachment')" />
                <el-input v-model="attachmentNote" placeholder="附件说明（可选）" maxlength="120" />
                <el-button :loading="busy === 'attachments'" @click="uploadAttachment">
                  <Paperclip :size="15" /> 上传附件
                </el-button>
              </div>
            </details>
          </section>
        </aside>
      </div>

      <div v-if="state?.versions.length" class="version-compare">
        <ArrowRightLeft :size="15" />
        <span>审核结果与版本一一对应：V1 为首次提交，V2 起可能是法务修订稿或对方返回版本。</span>
      </div>
    </template>
  </section>

    <el-dialog v-model="reviewDialog" title="提交法务审核结论" width="580px">
      <el-form label-position="top">
        <el-form-item label="审核结论">
          <el-select v-model="reviewForm.conclusion" aria-label="审核结论">
            <el-option
              v-for="option in conclusionOptions"
              :key="option.value"
              :label="option.label"
              :value="option.value"
            />
          </el-select>
        </el-form-item>
        <p class="muted dialog-hint">
          「无需修改」直接结束流程；「需要修改 / 补充材料」退回业务经办人与对方协商；「不建议签署」终止流程。
        </p>
        <el-form-item label="审核意见（对经办人可见）">
          <el-input v-model="reviewForm.opinion" type="textarea" :rows="4" maxlength="2000" show-word-limit />
        </el-form-item>
        <el-form-item label="内部备注（仅法务与管理员可见）">
          <el-input v-model="reviewForm.internal_note" type="textarea" :rows="2" maxlength="2000" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="reviewDialog = false">取消</el-button>
        <el-button type="primary" :loading="busy.includes('submit')" @click="submitReview">
          提交结论
        </el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="revisionDialog" title="上传法务修订稿" width="520px">
      <p class="muted">
        修订稿会作为新版本上传（标记为「法务修订稿」），提交审核结论后会退回业务经办人，由业务与对方协商。
      </p>
      <input type="file" aria-label="选择法务修订稿" @change="pickFile($event, 'revision')" />
      <el-input v-model="revisionNote" placeholder="修订说明，例如：责任上限调整为合同金额的 20%" maxlength="255" />
      <template #footer>
        <el-button @click="revisionDialog = false">取消</el-button>
        <el-button type="primary" :loading="busy === 'legal-revision'" @click="uploadRevision">
          上传修订稿
        </el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="responseDialog" title="协商结果反馈" width="540px">
      <el-form label-position="top">
        <el-form-item label="处理方式">
          <el-select v-model="responseForm.decision" aria-label="协商结果">
            <el-option
              v-for="option in responseOptions"
              :key="option.value"
              :label="option.label"
              :value="option.value"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="说明">
          <el-input v-model="responseForm.comment" type="textarea" :rows="3" maxlength="2000" />
        </el-form-item>
        <el-form-item v-if="responseForm.decision === 'UPLOADED'" label="对方返回的合同版本">
          <input type="file" aria-label="选择对方返回的合同版本" @change="pickFile($event, 'response')" />
        </el-form-item>
      </el-form>
      <p class="muted">
        协商一致或上传对方版本后进入「待复审」；仍需修改会回到原审核员继续判断。
      </p>
      <template #footer>
        <el-button @click="responseDialog = false">取消</el-button>
        <el-button type="primary" :loading="busy === 'business-response'" @click="submitResponse">
          提交
        </el-button>
      </template>
    </el-dialog>
</template>

<style scoped>
.workflow-panel {
  padding: 0;
  overflow: hidden;
}
.workflow-hero {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 24px;
  padding: 22px 24px 20px;
  background:
    radial-gradient(circle at 88% 10%, rgba(36, 87, 214, 0.12), transparent 34%),
    linear-gradient(135deg, #f7faff 0%, #ffffff 62%);
  border-bottom: 1px solid #e1e7ef;
}
.hero-copy {
  min-width: 0;
}
.hero-kicker {
  color: #2457d6;
  font-size: 0.72rem;
  font-weight: 700;
  letter-spacing: 0.08em;
}
.hero-copy h2 {
  margin: 4px 0 6px;
  color: #16253b;
  font-size: 1.12rem;
}
.hero-sub {
  margin: 0 0 12px;
  color: #53647a;
  font-size: 0.82rem;
}
.hero-meta {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}
.hero-meta span {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  min-height: 26px;
  padding: 3px 9px;
  border: 1px solid #e1e7ef;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.8);
  color: #53647a;
  font-size: 0.75rem;
}
.hero-meta span.is-owner {
  border-color: rgba(36, 87, 214, 0.2);
  background: #eef4ff;
  color: #2457d6;
}
.hero-status {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 7px;
  flex: 0 0 auto;
}
.hero-status > span {
  color: #53647a;
  font-size: 0.72rem;
}
.hero-status :deep(.status-badge) {
  min-height: 32px;
  padding: 6px 12px;
  font-size: 0.86rem;
}
.workflow-actions {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
  padding: 12px 24px;
  border-bottom: 1px solid #e1e7ef;
  background: #fff;
}
.action-group {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}
.workflow-body {
  display: grid;
  grid-template-columns: minmax(0, 1.35fr) minmax(300px, 0.85fr);
  gap: 24px;
  padding: 20px 24px 8px;
}
.section-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 16px;
  margin-bottom: 14px;
}
.section-head h3 {
  margin: 0;
  color: #16253b;
  font-size: 0.94rem;
}
.section-head p {
  margin: 4px 0 0;
  color: #53647a;
  font-size: 0.76rem;
}
.section-head.compact {
  margin-bottom: 10px;
}
.count-pill {
  flex: 0 0 auto;
  padding: 3px 9px;
  border-radius: 999px;
  background: #f1f5fb;
  color: #53647a;
  font-size: 0.72rem;
}
.empty-state {
  margin: 0;
  padding: 30px 18px;
  border: 1px dashed #d6dfec;
  border-radius: 10px;
  color: #53647a;
  background: #fbfcfe;
  font-size: 0.82rem;
  text-align: center;
}
.flow-timeline {
  position: relative;
  list-style: none;
  margin: 0;
  padding: 0 0 0 22px;
}
.flow-timeline::before {
  content: '';
  position: absolute;
  left: 7px;
  top: 8px;
  bottom: 8px;
  width: 1px;
  background: #dfe7f2;
}
.flow-item {
  position: relative;
  padding-bottom: 14px;
}
.flow-node {
  position: absolute;
  left: -22px;
  top: 14px;
  z-index: 1;
  display: grid;
  place-items: center;
  width: 16px;
  height: 16px;
  border: 2px solid #fff;
  border-radius: 50%;
  background: #a9b8ce;
  color: #fff;
  box-shadow: 0 0 0 1px #dfe7f2;
}
.flow-item.success .flow-node {
  background: #23715a;
}
.flow-item.warning .flow-node {
  background: #946200;
}
.flow-item.danger .flow-node {
  background: #b42332;
}
.flow-item.info .flow-node {
  background: #2457d6;
}
.flow-card {
  padding: 12px 14px;
  border: 1px solid #e1e7ef;
  border-radius: 10px;
  background: #fff;
  transition: border-color 160ms ease, box-shadow 160ms ease;
}
.flow-item.latest .flow-card {
  border-color: rgba(36, 87, 214, 0.28);
  box-shadow: 0 4px 16px rgba(36, 87, 214, 0.06);
}
.flow-top {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 10px;
}
.flow-title {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}
.flow-title strong {
  color: #16253b;
  font-size: 0.88rem;
}
.flow-kind {
  color: #53647a;
  font-size: 0.7rem;
  padding: 2px 6px;
  border-radius: 4px;
  background: #f1f5fb;
}
.flow-status {
  flex: 0 0 auto;
  padding: 3px 8px;
  border-radius: 999px;
  font-size: 0.72rem;
  font-weight: 600;
}
.flow-status.info {
  background: #eef4ff;
  color: #2457d6;
}
.flow-status.success {
  background: #eaf5f1;
  color: #23715a;
}
.flow-status.warning {
  background: #fbf3e4;
  color: #946200;
}
.flow-status.danger {
  background: #fbecef;
  color: #b42332;
}
.flow-desc {
  margin: 8px 0 6px;
  color: #334155;
  font-size: 0.82rem;
  line-height: 1.65;
  white-space: pre-wrap;
}
.flow-internal {
  display: flex;
  align-items: flex-start;
  gap: 5px;
  margin: 0 0 6px;
  color: #946200;
  font-size: 0.76rem;
}
.flow-meta {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
  align-items: center;
  color: #53647a;
  font-size: 0.73rem;
}
.latest-pill {
  padding: 2px 7px;
  border-radius: 999px;
  background: #eef4ff;
  color: #2457d6;
  font-weight: 600;
}
.side-stack {
  display: grid;
  gap: 16px;
  align-content: start;
}
.side-card {
  padding: 14px;
  border: 1px solid #e1e7ef;
  border-radius: 10px;
  background: #fff;
}
.version-list,
.attachment-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: grid;
  gap: 8px;
}
.version-list li {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 9px;
  border: 1px solid #e8edf5;
  border-radius: 8px;
  background: #fbfcfe;
}
.version-list li.current {
  border-color: rgba(36, 87, 214, 0.32);
  background: #f5f8ff;
}
.version-mark {
  flex: 0 0 auto;
  display: grid;
  place-items: center;
  width: 34px;
  height: 34px;
  border-radius: 8px;
  background: #eef4ff;
  color: #2457d6;
  font-size: 0.74rem;
  font-weight: 700;
}
.version-info {
  min-width: 0;
  flex: 1;
}
.version-info strong {
  display: block;
  overflow: hidden;
  color: #16253b;
  font-size: 0.8rem;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.version-info span,
.version-info small {
  display: block;
  margin-top: 3px;
  color: #53647a;
  font-size: 0.71rem;
}
.attachment-list li {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 2px;
  border-bottom: 1px dashed #e8edf5;
}
.attachment-list li:last-child {
  border-bottom: 0;
}
.attachment-list li > div {
  min-width: 0;
  flex: 1;
}
.attachment-list strong,
.attachment-list span {
  display: block;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.attachment-list strong {
  color: #16253b;
  font-size: 0.78rem;
}
.attachment-list span {
  color: #53647a;
  font-size: 0.71rem;
}
.muted,
.small-empty {
  color: #53647a;
  font-size: 0.76rem;
}
.small-empty {
  margin: 4px 0 8px;
}
.upload-drawer {
  margin-top: 10px;
  border-top: 1px dashed #e1e7ef;
  padding-top: 8px;
}
.upload-drawer summary {
  color: #2457d6;
  cursor: pointer;
  font-size: 0.78rem;
  list-style: none;
}
.upload-drawer summary::-webkit-details-marker {
  display: none;
}
.upload-drawer summary::before {
  content: '+';
  display: inline-grid;
  place-items: center;
  width: 16px;
  height: 16px;
  margin-right: 5px;
  border-radius: 50%;
  background: #eef4ff;
  font-size: 0.8rem;
}
.attachment-form {
  display: grid;
  gap: 8px;
  margin-top: 9px;
}
.attachment-form input[type='file'] {
  min-width: 0;
  color: #53647a;
  font-size: 0.74rem;
}
.version-compare {
  display: flex;
  gap: 7px;
  align-items: center;
  margin: 0 24px;
  padding: 10px 0 16px;
  border-top: 1px solid #eef2f7;
  color: #53647a;
  font-size: 0.74rem;
}
.error-text {
  margin: 16px 24px;
}
.dialog-hint {
  margin: -4px 0 10px;
  font-size: 0.8rem;
}
@media (max-width: 1080px) {
  .workflow-body {
    grid-template-columns: 1fr;
  }
  .workflow-hero {
    padding: 18px;
  }
  .workflow-actions {
    padding: 10px 18px;
  }
  .workflow-body {
    padding: 16px 18px 6px;
  }
}
@media (max-width: 640px) {
  .hero-status {
    align-items: flex-start;
  }
  .workflow-hero {
    flex-direction: column;
  }
  .flow-top {
    flex-direction: column;
  }
}
</style>

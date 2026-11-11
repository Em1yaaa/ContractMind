<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import {
  ArrowRightLeft,
  CheckCircle2,
  ClipboardCheck,
  Download,
  FilePlus2,
  Inbox,
  Lock,
  Paperclip,
  RotateCcw,
  Send,
} from 'lucide-vue-next'
import { ElMessage, ElMessageBox } from 'element-plus'
import { api, download, errorMessage } from '../api/client'
import type {
  ApprovalDecision,
  Contract,
  ContractAttachmentRow,
  ReviewConclusion,
  WorkflowState,
} from '../types'
import { conclusionLabels, dateTime, decisionLabels, sizeLabel } from '../utils/format'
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
const approveDialog = ref(false)
const approveForm = ref<{ decision: ApprovalDecision; comment: string }>({
  decision: 'APPROVED',
  comment: '',
})
const versionDialog = ref(false)
const versionFile = ref<File | null>(null)
const versionNote = ref('')
const attachmentFile = ref<File | null>(null)
const attachmentNote = ref('')
const versionSelect = ref<number | null>(null)

const contract = computed(() => state.value?.contract || props.contract)
const permissions = computed(() => state.value?.permissions)
const currentVersion = computed(() => contract.value?.version || 1)
const openReview = computed(() => state.value?.open_review || null)
const conclusionOptions = Object.entries(conclusionLabels).map(([value, label]) => ({ value, label }))
const decisionOptions = Object.entries(decisionLabels).map(([value, label]) => ({ value, label }))

async function load() {
  loading.value = true
  error.value = ''
  try {
    state.value = (await api.get<WorkflowState>(`/contracts/${props.contractId}/workflow`)).data
    versionSelect.value = state.value.contract.version
    attachments.value = (await api.get<ContractAttachmentRow[]>(`/contracts/${props.contractId}/attachments`)).data
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    loading.value = false
  }
}
async function act(path: string, payload?: unknown, method: 'post' = 'post') {
  busy.value = path
  try {
    await api[method](`/contracts/${props.contractId}/${path}`, payload)
    await load()
    emit('changed')
  } catch (e) {
    ElMessage.error(errorMessage(e))
  } finally {
    busy.value = ''
  }
}
async function claim() {
  await act('claim')
  ElMessage.success('已领取，合同进入你的审核任务')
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
async function startRereview() {
  await act('legal-reviews', { internal_note: '' })
  ElMessage.success('已发起复核，请提交本轮独立审核结论')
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
  ElMessage.success('审核结论已提交')
}
async function submitApproval() {
  await act('approvals', approveForm.value)
  approveDialog.value = false
  ElMessage.success('审批结论已记录')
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
    versionDialog.value = false
    versionFile.value = null
    versionNote.value = ''
    await load()
    emit('changed')
    ElMessage.success('新版本已上传，AI 预审已自动开始')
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
function pickFile(event: Event, target: 'version' | 'attachment') {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0] || null
  if (target === 'version') versionFile.value = file
  else attachmentFile.value = file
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
    await download(
      `/contracts/${props.contractId}/attachments/${row.id}/file`,
      row.original_filename,
    )
  } catch (e) {
    ElMessage.error(errorMessage(e))
  }
}
function onVersionCompare() {
  if (versionSelect.value && versionSelect.value !== currentVersion.value) {
    ElMessage.info(`正在查看 V${versionSelect.value} 的历史审核结果`)
  }
}
onMounted(load)
defineExpose({ load })
</script>

<template>
  <section class="panel workflow-panel">
    <div class="workflow-head">
      <div>
        <span class="eyebrow">COLLABORATION</span>
        <h2>流程与审核记录</h2>
        <p>
          当前步骤
          <StatusBadge v-if="contract" :status="contract.workflow_status" />
          <span class="tag-outline">业务版本 V{{ currentVersion }}</span>
          <span class="tag-outline">审核结果 v{{ contract?.review_version || 0 }}</span>
          <span v-if="contract?.owner_name">提交人 {{ contract.owner_name }}</span>
          <span v-if="contract?.claimed_by_name">领取人 {{ contract.claimed_by_name }}</span>
        </p>
      </div>
      <div class="workflow-actions">
        <el-button
          v-if="permissions?.can_claim && !contract?.claimed_by_id"
          type="primary"
          :loading="busy === 'claim'"
          @click="claim"
        >
          <Inbox :size="15" />
          领取审核
        </el-button>
        <el-button v-if="contract?.claimed_by_name && permissions?.can_claim" text @click="release">
          释放
        </el-button>
        <el-button
          v-if="permissions?.can_submit_review && openReview"
          type="primary"
          @click="openReviewSubmit"
        >
          <Send :size="15" />
          提交审核结论
        </el-button>
        <el-button v-if="permissions?.can_rereview" @click="startRereview">
          <RotateCcw :size="15" />
          发起复核
        </el-button>
        <el-button v-if="permissions?.can_approve" type="primary" @click="approveDialog = true">
          <ClipboardCheck :size="15" />
          审批
        </el-button>
        <el-button v-if="permissions?.can_upload_version" @click="versionDialog = true">
          <FilePlus2 :size="15" />
          上传新版本
        </el-button>
      </div>
    </div>

    <p v-if="error" class="error-text">{{ error }}</p>
    <el-skeleton v-else-if="loading && !state" :rows="3" animated />

    <div v-else class="workflow-grid">
      <div class="workflow-column">
        <h3>法务审核轮次</h3>
        <p v-if="!state?.reviews.length" class="muted">
          尚未产生人工审核记录。AI 预审完成后合同会进入共享审核池。
        </p>
        <ol v-else class="workflow-timeline">
          <li v-for="review in state.reviews" :key="review.id">
            <div class="timeline-head">
              <strong>{{ review.reviewer_name || '未命名审核员' }}</strong>
              <span class="tag-outline">第 {{ review.review_round }} 轮 · V{{ review.contract_version }}</span>
              <span v-if="review.status === 'CLAIMED'" class="tag-outline">审核中</span>
              <span v-else class="tag-outline success">{{ review.conclusion_label }}</span>
            </div>
            <p class="timeline-opinion">{{ review.opinion || '尚未提交审核意见' }}</p>
            <p v-if="review.internal_note" class="timeline-internal">
              <Lock :size="13" />
              内部备注：{{ review.internal_note }}
            </p>
            <small class="muted">
              领取 {{ dateTime(review.claimed_at) }} · 提交 {{ dateTime(review.submitted_at) }}
            </small>
          </li>
        </ol>

        <h3>审批记录</h3>
        <p v-if="!state?.approvals.length" class="muted">尚无审批结论。法务通过后由合同审批人决定。</p>
        <ul v-else class="approval-list">
          <li v-for="approval in state.approvals" :key="approval.id">
            <CheckCircle2 :size="15" />
            <div>
              <strong>{{ approval.decision_label }}</strong>
              <span class="muted"> · {{ approval.approver_name }} · {{ dateTime(approval.decided_at) }}</span>
              <p>{{ approval.comment || '未填写审批意见' }}</p>
            </div>
          </li>
        </ul>
      </div>

      <div class="workflow-column">
        <h3>合同版本</h3>
        <ul class="version-list">
          <li v-for="version in state?.versions || []" :key="version.id">
            <div>
              <strong>V{{ version.version_no }}</strong>
              <span class="muted">
                {{ version.original_filename }} · {{ sizeLabel(version.file_size) }}
                <em v-if="version.is_current">（当前）</em>
              </span>
              <p class="muted">{{ version.change_note || '未填写修改说明' }} · {{ version.uploaded_by_name }}</p>
            </div>
            <el-button text aria-label="下载历史版本" @click="downloadVersion(version.version_no)">
              <Download :size="16" />
            </el-button>
          </li>
        </ul>

        <h3>补充材料</h3>
        <ul v-if="attachments.length" class="version-list">
          <li v-for="row in attachments" :key="row.id">
            <div>
              <strong>{{ row.original_filename }}</strong>
              <span class="muted"> {{ sizeLabel(row.file_size) }} · {{ row.note || '无备注' }}</span>
            </div>
            <el-button text aria-label="下载附件" @click="downloadAttachment(row)">
              <Download :size="16" />
            </el-button>
          </li>
        </ul>
        <p v-else class="muted">暂无补充材料。</p>
        <div v-if="permissions?.can_upload_attachment" class="attachment-form">
          <input type="file" aria-label="选择补充材料" @change="pickFile($event, 'attachment')" />
          <el-input v-model="attachmentNote" placeholder="附件说明（可选）" maxlength="120" />
          <el-button :loading="busy === 'attachments'" @click="uploadAttachment">
            <Paperclip :size="15" />
            上传附件
          </el-button>
        </div>
      </div>
    </div>

    <el-dialog v-model="reviewDialog" title="提交法务审核结论" width="560px">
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
        <el-form-item label="审核意见（对经办人与审批人可见）">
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

    <el-dialog v-model="approveDialog" title="最终审批" width="520px">
      <el-form label-position="top">
        <el-form-item label="审批结论">
          <el-select v-model="approveForm.decision" aria-label="审批结论">
            <el-option
              v-for="option in decisionOptions"
              :key="option.value"
              :label="option.label"
              :value="option.value"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="审批意见">
          <el-input v-model="approveForm.comment" type="textarea" :rows="3" maxlength="2000" />
        </el-form-item>
      </el-form>
      <p class="muted">法务审核通过不等于公司批准；审批结论会记录审批人、时间与意见。</p>
      <template #footer>
        <el-button @click="approveDialog = false">取消</el-button>
        <el-button type="primary" :loading="busy === 'approvals'" @click="submitApproval">
          提交审批
        </el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="versionDialog" title="上传新版本" width="520px">
      <p class="muted">
        当前为 V{{ currentVersion }}。上传后原件与历史审核记录都会保留，系统会自动重新执行 AI 预审。
      </p>
      <input type="file" aria-label="选择新版本文件" @change="pickFile($event, 'version')" />
      <el-input v-model="versionNote" placeholder="修改说明，例如：按法务意见调整责任上限" maxlength="255" />
      <template #footer>
        <el-button @click="versionDialog = false">取消</el-button>
        <el-button type="primary" :loading="busy === 'versions'" @click="uploadVersion">
          上传并重新预审
        </el-button>
      </template>
    </el-dialog>

    <div v-if="state?.versions.length" class="version-compare">
      <ArrowRightLeft :size="15" />
      <span>审核结果按版本独立保存，切换上方版本可回看历史。</span>
      <el-select v-model="versionSelect" size="small" aria-label="选择历史版本" @change="onVersionCompare">
        <el-option
          v-for="version in state.versions"
          :key="version.id"
          :value="version.version_no"
          :label="`V${version.version_no}`"
        />
      </el-select>
    </div>
  </section>
</template>

<style scoped>
.workflow-panel {
  padding: 18px 20px;
}
.workflow-head {
  display: flex;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
  align-items: flex-start;
}
.workflow-head h2 {
  margin: 2px 0 6px;
  font-size: 1.05rem;
}
.workflow-head p {
  margin: 0;
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
  align-items: center;
  color: var(--muted, #64748b);
  font-size: 0.86rem;
}
.workflow-actions {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}
.workflow-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.25fr) minmax(0, 1fr);
  gap: 24px;
  margin-top: 14px;
}
.workflow-column h3 {
  font-size: 0.9rem;
  margin: 12px 0 8px;
}
.workflow-timeline,
.approval-list,
.version-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: grid;
  gap: 10px;
}
.workflow-timeline li,
.approval-list li,
.version-list li {
  border: 1px solid rgba(15, 44, 92, 0.1);
  border-radius: 10px;
  padding: 10px 12px;
  background: rgba(248, 250, 252, 0.7);
}
.timeline-head {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
  align-items: center;
}
.timeline-opinion {
  margin: 6px 0 4px;
  font-size: 0.86rem;
  white-space: pre-wrap;
}
.timeline-internal {
  margin: 0 0 4px;
  font-size: 0.8rem;
  display: flex;
  gap: 6px;
  align-items: center;
  color: #b45309;
}
.approval-list li {
  display: flex;
  gap: 10px;
  align-items: flex-start;
}
.approval-list p {
  margin: 4px 0 0;
  font-size: 0.85rem;
}
.version-list li {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
}
.version-list p {
  margin: 2px 0 0;
  font-size: 0.78rem;
}
.attachment-form {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
  margin-top: 8px;
}
.version-compare {
  display: flex;
  gap: 8px;
  align-items: center;
  margin-top: 14px;
  color: var(--muted, #64748b);
  font-size: 0.8rem;
}
@media (max-width: 1080px) {
  .workflow-grid {
    grid-template-columns: 1fr;
  }
}
</style>

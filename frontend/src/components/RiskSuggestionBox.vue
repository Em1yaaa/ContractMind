<script setup lang="ts">
import { computed, ref } from 'vue'
import { CheckCircle2, Lightbulb, ShieldCheck, XCircle } from 'lucide-vue-next'
import { ElMessage } from 'element-plus'
import { api, errorMessage } from '../api/client'
import type { ContractRiskSuggestion } from '../types'
import { dateTime } from '../utils/format'

const props = defineProps<{
  contractId: number
  suggestion: ContractRiskSuggestion
  canReview: boolean
}>()
const emit = defineEmits<{ changed: [] }>()
const busy = ref(false)
const editDialog = ref(false)
const editText = ref('')
const rejectDialog = ref(false)
const rejectReason = ref('')
const alternativeOpen = ref(false)

const locked = computed(() => props.suggestion.status === 'PUBLISHED')
const alternatives = computed(() => props.suggestion.alternatives || [])
const statusTone = computed(() =>
  props.suggestion.status === 'PUBLISHED'
    ? 'success'
    : props.suggestion.status === 'REJECTED'
      ? 'danger'
      : 'warning',
)

async function call(path: string, body: unknown) {
  busy.value = true
  try {
    await api.post(`/contracts/${props.contractId}/risk-suggestions/${props.suggestion.id}/${path}`, body)
    emit('changed')
    return true
  } catch (e) {
    ElMessage.error(errorMessage(e))
    return false
  } finally {
    busy.value = false
  }
}
async function adopt(alternativeIndex?: number) {
  if (await call('adopt', { alternative_index: alternativeIndex ?? null })) {
    ElMessage.success(alternativeIndex === undefined ? '已采纳该建议' : '已采用备选方案')
    alternativeOpen.value = false
  }
}
function openEdit() {
  editText.value = props.suggestion.final_text || props.suggestion.ai_text || ''
  editDialog.value = true
}
async function saveEdit() {
  if (!editText.value.trim()) {
    ElMessage.warning('建议内容不能为空')
    return
  }
  if (await call('edit', { final_text: editText.value.trim() })) {
    ElMessage.success('已保存修改后的建议')
    editDialog.value = false
  }
}
async function reject() {
  if (!rejectReason.value.trim()) {
    ElMessage.warning('请填写拒绝原因')
    return
  }
  if (await call('reject', { reason: rejectReason.value.trim() })) {
    ElMessage.success('已拒绝该建议')
    rejectDialog.value = false
  }
}
</script>

<template>
  <section class="risk-treatment" :class="{ 'is-locked': locked }">
    <header>
      <span class="suggestion-title">
        <Lightbulb :size="14" />
        修改建议
        <span class="status-badge" :class="statusTone">{{ suggestion.status_label }}</span>
        <span class="tag-outline">{{ suggestion.source_label }}</span>
      </span>
      <span v-if="suggestion.reviewer_name" class="muted small">
        {{ suggestion.reviewer_name }} · {{ dateTime(suggestion.published_at) }}
      </span>
    </header>

    <template v-if="canReview">
      <div v-if="suggestion.enterprise_text" class="suggestion-block">
        <h4><ShieldCheck :size="13" /> 企业预设建议</h4>
        <p class="pre-wrap">{{ suggestion.enterprise_text }}</p>
      </div>
      <div v-if="suggestion.standard_text" class="suggestion-block">
        <h4><ShieldCheck :size="13" /> 关联标准条款</h4>
        <p class="pre-wrap">{{ suggestion.standard_text }}</p>
      </div>
      <div v-if="suggestion.ai_text" class="suggestion-block">
        <h4><Lightbulb :size="13" /> AI 结合原文的建议</h4>
        <p class="pre-wrap">{{ suggestion.ai_text }}</p>
        <small class="muted">{{ suggestion.generated_by }} · 需人工确认，AI 不直接修改合同</small>
      </div>
      <div v-if="suggestion.final_text && suggestion.status !== 'PROPOSED'" class="suggestion-block final">
        <h4><CheckCircle2 :size="13" /> 审核员确认文本（{{ suggestion.status_label }}）</h4>
        <p class="pre-wrap">{{ suggestion.final_text }}</p>
        <small v-if="suggestion.reviewer_note" class="muted">备注：{{ suggestion.reviewer_note }}</small>
      </div>
      <div v-if="suggestion.reject_reason" class="suggestion-block rejected">
        <h4><XCircle :size="13" /> 已拒绝</h4>
        <p>原因：{{ suggestion.reject_reason }}</p>
      </div>

      <div v-if="!locked" class="suggestion-actions">
        <el-button size="small" type="primary" :loading="busy" @click="adopt()">采纳建议</el-button>
        <el-button size="small" :disabled="busy" @click="openEdit">编辑</el-button>
        <el-dropdown v-if="alternatives.length" trigger="click" @command="adopt">
          <el-button size="small" :disabled="busy">选择备选方案</el-button>
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item
                v-for="(alternative, index) in alternatives"
                :key="index"
                :command="index"
              >
                {{ alternative.label }}
              </el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
        <el-button size="small" text type="danger" :disabled="busy" @click="rejectDialog = true">
          拒绝
        </el-button>
      </div>
      <p v-else class="muted small">该修改意见已发布给业务经办人，如需调整请重新发起审核。</p>
    </template>

    <template v-else>
      <p v-if="suggestion.final_text" class="suggestion-block final pre-wrap">
        {{ suggestion.final_text }}
      </p>
      <p v-else class="muted small">该建议尚未发布。</p>
    </template>

    <el-dialog v-model="editDialog" title="编辑修改建议" width="600px">
      <el-input v-model="editText" type="textarea" :rows="6" maxlength="6000" show-word-limit />
      <template #footer>
        <el-button @click="editDialog = false">取消</el-button>
        <el-button type="primary" :loading="busy" @click="saveEdit">保存</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="rejectDialog" title="拒绝修改建议" width="480px">
      <el-input v-model="rejectReason" type="textarea" :rows="3" maxlength="2000" placeholder="请说明拒绝原因，便于后续追溯" />
      <template #footer>
        <el-button @click="rejectDialog = false">取消</el-button>
        <el-button type="danger" :loading="busy" @click="reject">确认拒绝</el-button>
      </template>
    </el-dialog>
  </section>
</template>

<style scoped>
.risk-treatment {
  margin: 4px 0 12px 18px;
  border-left: 3px solid #cfe0ff;
  background: #f8faff;
  border-radius: 0 8px 8px 0;
  padding: 10px 12px;
}
.risk-treatment.is-locked {
  border-left-color: #b9e3d5;
  background: #f6fbf9;
}
header {
  display: flex;
  justify-content: space-between;
  gap: 10px;
  align-items: center;
  flex-wrap: wrap;
}
.suggestion-title {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-weight: 600;
  font-size: 0.82rem;
  color: #1f3557;
}
.suggestion-block {
  margin-top: 8px;
  font-size: 0.82rem;
  color: #33465f;
}
.suggestion-block h4 {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  margin: 0 0 3px;
  font-size: 0.76rem;
  color: #5a7291;
  font-weight: 600;
}
.suggestion-block p {
  margin: 0;
  line-height: 1.55;
}
.suggestion-block.final {
  border-top: 1px dashed #d7e3f4;
  padding-top: 8px;
}
.suggestion-block.rejected p {
  color: #a13a48;
}
.suggestion-actions {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
  margin-top: 10px;
}
.pre-wrap {
  white-space: pre-wrap;
}
.small {
  font-size: 0.72rem;
}
</style>

<script setup lang="ts">
import { computed, reactive, ref } from 'vue'
import { Filter, Search } from 'lucide-vue-next'
import { ElMessage } from 'element-plus'
import { api, errorMessage } from '../api/client'
import type { Level, Risk } from '../types'
import RiskCard from './RiskCard.vue'
const props = defineProps<{ risks: Risk[] }>(),
  emit = defineEmits<{ locate: [risk: Risk]; ask: [question: string] }>()
const level = ref('ALL'),
  query = ref(''),
  editing = ref<Risk | null>(null),
  saving = ref(false)
const form = reactive({
  is_correct: true,
  corrected_risk_level: 'MEDIUM' as Level,
  corrected_risk_type: '',
  corrected_suggestion: '',
  comment: '',
})
const visible = computed(() =>
  props.risks.filter(
    (r) =>
      (level.value === 'ALL' || r.risk_level === level.value) &&
      (!query.value || `${r.risk_name}${r.evidence}`.includes(query.value)),
  ),
)
function edit(risk: Risk) {
  editing.value = risk
  Object.assign(form, {
    is_correct: true,
    corrected_risk_level: risk.risk_level,
    corrected_risk_type: risk.risk_type,
    corrected_suggestion: risk.suggested_clause,
    comment: '',
  })
}
async function save() {
  if (!editing.value) return
  saving.value = true
  try {
    await api.post(`/risks/${editing.value.id}/feedback`, form)
    ElMessage.success('修正反馈已保存，审核原结果保持可追溯')
    editing.value = null
  } catch (e) {
    ElMessage.error(errorMessage(e))
  } finally {
    saving.value = false
  }
}
</script>
<template>
  <div class="risk-panel">
    <div class="risk-filters">
      <div class="risk-filter-tabs">
        <button
          v-for="item in [
            { value: 'ALL', label: '全部' },
            { value: 'HIGH', label: '高风险' },
            { value: 'MEDIUM', label: '中风险' },
            { value: 'LOW', label: '低风险' },
          ]"
          :key="item.value"
          :class="{ active: level === item.value }"
          @click="level = item.value"
        >
          {{ item.label }}
          <span>
            {{
              item.value === 'ALL' ? risks.length : risks.filter((r) => r.risk_level === item.value).length
            }}
          </span>
        </button>
      </div>
      <el-input v-model="query" placeholder="搜索风险或证据" clearable aria-label="搜索风险">
        <template #prefix><Search :size="15" /></template>
      </el-input>
    </div>
    <div class="risk-order">
      <Filter :size="13" />
      按风险等级排序 · 点击证据定位原文
    </div>
    <RiskCard
      v-for="(risk, index) in visible"
      :key="risk.id"
      :risk="risk"
      :initial-open="index === 0"
      @locate="emit('locate', $event)"
      @feedback="edit"
      @ask="emit('ask', $event)"
    />
    <div v-if="!visible.length" class="empty-inline">
      {{ risks.length ? '没有匹配的风险。' : '当前未输出风险，不代表合同不存在风险。请核对审核状态与警告。' }}
    </div>
    <el-dialog :model-value="!!editing" title="修正风险反馈" width="580px" @close="editing = null">
      <el-form label-position="top">
        <el-form-item label="判断是否正确">
          <el-radio-group v-model="form.is_correct">
            <el-radio :value="true">正确</el-radio>
            <el-radio :value="false">误报</el-radio>
          </el-radio-group>
        </el-form-item>
        <div class="form-grid">
          <el-form-item label="修正风险等级">
            <el-select v-model="form.corrected_risk_level">
              <el-option label="高风险" value="HIGH" />
              <el-option label="中风险" value="MEDIUM" />
              <el-option label="低风险" value="LOW" />
            </el-select>
          </el-form-item>
          <el-form-item label="修正风险类型">
            <el-input v-model="form.corrected_risk_type" maxlength="80" />
          </el-form-item>
        </div>
        <el-form-item label="修正建议">
          <el-input v-model="form.corrected_suggestion" type="textarea" :rows="4" maxlength="5000" />
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="form.comment" type="textarea" :rows="2" maxlength="2000" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="editing = null">取消</el-button>
        <el-button type="primary" :loading="saving" @click="save">保存反馈</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import {
  LocateFixed,
  ChevronDown,
  ThumbsUp,
  ThumbsDown,
  MessageSquareText,
  Copy,
  Check,
} from 'lucide-vue-next'
import { ElMessage } from 'element-plus'
import { api, errorMessage } from '../api/client'
import type { Risk } from '../types'
import RiskBadge from './RiskBadge.vue'
const props = defineProps<{ risk: Risk; initialOpen?: boolean }>()
const emit = defineEmits<{ locate: [risk: Risk]; feedback: [risk: Risk]; ask: [question: string] }>()
const open = ref(props.initialOpen || false),
  feedback = ref<boolean | null>(null),
  saving = ref(false),
  copied = ref(false)
function toggleRisk() {
  open.value = !open.value
  emit('locate', props.risk)
}
async function save(correct: boolean) {
  saving.value = true
  try {
    await api.post(`/risks/${props.risk.id}/feedback`, { is_correct: correct })
    feedback.value = correct
    ElMessage.success('反馈已保存')
  } catch (e) {
    ElMessage.error(errorMessage(e))
  } finally {
    saving.value = false
  }
}
async function copy() {
  try {
    await navigator.clipboard.writeText(props.risk.suggested_clause)
    copied.value = true
    setTimeout(() => (copied.value = false), 2000)
  } catch {
    ElMessage.error('复制失败，请手动选择建议文本复制')
  }
}
</script>
<template>
  <article class="risk-card" :class="risk.risk_level.toLowerCase()">
    <button class="risk-card-heading" :aria-expanded="open" @click="toggleRisk">
      <RiskBadge :level="risk.risk_level" />
      <h4>{{ risk.risk_name }}</h4>
      <ChevronDown :size="16" :class="{ rotated: open }" />
    </button>
    <div class="risk-card-meta">
      <span>{{ risk.clause_number || '相关条款' }} · 第 {{ risk.page_number || '?' }} 页</span>
      <span>
        {{ risk.source === 'HYBRID' ? '规则 + 模型' : risk.source === 'RULE' ? '企业规则' : '模型分析'
        }}{{ risk.provider === 'mock' ? ' · Mock' : '' }}
      </span>
      <span>置信度 {{ Math.round(risk.confidence * 100) }}%</span>
    </div>
    <template v-if="open">
      <button class="risk-evidence" @click="emit('locate', risk)">
        <span>
          原文证据
          <LocateFixed :size="13" />
        </span>
        <q>{{ risk.evidence }}</q>
      </button>
      <p class="risk-reason">{{ risk.reason }}</p>
      <div class="risk-impact">
        <strong>潜在影响</strong>
        <p>{{ risk.potential_impact }}</p>
      </div>
      <div class="suggestion-box">
        <div>
          <strong>建议修改</strong>
          <button class="icon-button" aria-label="复制建议条款" @click="copy">
            <Check v-if="copied" :size="14" />
            <Copy v-else :size="14" />
          </button>
        </div>
        <p>{{ risk.suggested_clause }}</p>
      </div>
      <div class="risk-feedback">
        <span>这条风险判断准确吗？</span>
        <button :class="{ chosen: feedback === true }" :disabled="saving" @click="save(true)">
          <ThumbsUp :size="13" />
          正确
        </button>
        <button :class="{ chosen: feedback === false }" :disabled="saving" @click="save(false)">
          <ThumbsDown :size="13" />
          误报
        </button>
        <button @click="emit('feedback', risk)">修正</button>
      </div>
      <button
        class="ask-risk"
        @click="emit('ask', `解释${risk.clause_number}的${risk.risk_name}风险，并给出修改建议`)"
      >
        <MessageSquareText :size="14" />
        进一步询问 AI 助手
      </button>
    </template>
  </article>
</template>

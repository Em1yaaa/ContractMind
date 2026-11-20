<script setup lang="ts">
import { nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { Send, MessageSquarePlus, Sparkles, ChevronDown, Copy } from 'lucide-vue-next'
import { ElMessage } from 'element-plus'
import { api, errorMessage } from '../api/client'
import type { Clause, ContractDetail, Message, Session } from '../types'
import type { CitationSource, CitationTarget } from '../utils/chatCitations'
import ChatCitations from './ChatCitations.vue'
const props = defineProps<{
    contractId: number
    initialQuestion?: string
    reviewVersion?: number
    clauses?: Clause[]
    logicalPages?: boolean
  }>(),
  emit = defineEmits<{ locate: [target: CitationTarget] }>()
const citationSources = reactive<Record<string, CitationSource>>({})
const sourceRequests = new Set<AbortController>()
let disposed = false
function sourceFor(version: number): CitationSource {
  return (
    citationSources[`${props.contractId}:${version}`] || {
      clauses: [],
      loading: false,
      error: '',
      logicalPages: false,
    }
  )
}
async function loadCitationSource(version: number, retry = false) {
  const contractId = props.contractId,
    key = `${contractId}:${version}`
  if (!retry && citationSources[key]) return
  if (citationSources[key]?.loading) return
  if (version > 0 && version === props.reviewVersion && props.clauses) {
    citationSources[key] = {
      clauses: props.clauses,
      logicalPages: Boolean(props.logicalPages),
      loading: false,
      error: '',
    }
    return
  }
  if (!version) {
    citationSources[key] = {
      clauses: [],
      logicalPages: false,
      loading: false,
      error: '这条历史回答未记录审核版本，暂不能确认对应原文。',
    }
    return
  }
  citationSources[key] = { clauses: [], logicalPages: false, loading: true, error: '' }
  const controller = new AbortController()
  sourceRequests.add(controller)
  try {
    const { data } = await api.get<ContractDetail>(`/contracts/${contractId}`, {
      params: { version },
      signal: controller.signal,
    })
    if (disposed || contractId !== props.contractId) return
    if (data.id !== contractId || data.review_version !== version || !Array.isArray(data.clauses))
      throw new Error('引用原文版本不一致，未展示其他版本内容。')
    citationSources[key] = {
      clauses: data.clauses,
      logicalPages: data.pages?.some((p) => p.extraction_method === 'DOCX_LOGICAL') || false,
      loading: false,
      error: '',
    }
  } catch (e) {
    if (!disposed && !controller.signal.aborted)
      citationSources[key] = { clauses: [], logicalPages: false, loading: false, error: errorMessage(e) }
  } finally {
    sourceRequests.delete(controller)
  }
}
const sessions = ref<Session[]>([]),
  sessionId = ref<number | null>(null),
  messages = ref<Message[]>([]),
  input = ref(''),
  loading = ref(false),
  sending = ref(false),
  pending = ref(''),
  error = ref(''),
  scrollArea = ref<HTMLElement>()
async function history() {
  if (!sessionId.value) {
    messages.value = []
    return
  }
  loading.value = true
  error.value = ''
  try {
    messages.value = (await api.get<Message[]>(`/chat/sessions/${sessionId.value}/messages`)).data
    await scroll()
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    loading.value = false
  }
}
async function scroll() {
  await nextTick()
  scrollArea.value?.scrollTo({
    top: scrollArea.value.scrollHeight,
    behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth',
  })
}
async function newSession() {
  sessionId.value = null
  messages.value = []
  input.value = ''
  error.value = ''
}
async function send() {
  const content = input.value.trim()
  if (!content || sending.value || loading.value) return
  sending.value = true
  pending.value = content
  error.value = ''
  await scroll()
  try {
    const created = !sessionId.value
    if (!sessionId.value) {
      const { data } = await api.post<Session>(`/contracts/${props.contractId}/chat/sessions`)
      sessionId.value = data.id
      sessions.value.unshift(data)
    }
    const response = await api.post<Message>(`/chat/sessions/${sessionId.value}/messages`, {
      content,
      review_version: props.reviewVersion,
    })
    pending.value = ''
    messages.value.push(
      {
        id: -Date.now(),
        role: 'user',
        content,
        citations: [],
        revision: null,
        provider: null,
        model: null,
        review_version: response.data.review_version,
      },
      response.data,
    )
    if (input.value.trim() === content) input.value = ''
    const active = sessions.value.find((s) => s.id === sessionId.value)
    if (active && created) active.title = content.slice(0, 80)
    await scroll()
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    pending.value = ''
    sending.value = false
  }
}
async function copyClause(text: string) {
  try {
    await navigator.clipboard.writeText(text)
    ElMessage.success('建议条款已复制')
  } catch {
    ElMessage.error('复制失败，请选择建议条款文本手动复制')
  }
}
onMounted(async () => {
  loading.value = true
  try {
    sessions.value = (await api.get<Session[]>(`/contracts/${props.contractId}/chat/sessions`)).data
    if (sessions.value[0]) {
      sessionId.value = sessions.value[0].id
      await history()
    }
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    loading.value = false
  }
  if (props.initialQuestion) input.value = props.initialQuestion
})
watch(
  () => props.initialQuestion,
  (q) => {
    if (q) input.value = q
  },
)
watch(
  () => [
    messages.value
      .filter((m) => m.role === 'assistant' && m.citations?.length)
      .map((m) => m.review_version || 0)
      .join(','),
    props.clauses,
    props.reviewVersion,
  ],
  () => {
    if (props.clauses && props.reviewVersion)
      citationSources[`${props.contractId}:${props.reviewVersion}`] = {
        clauses: props.clauses,
        logicalPages: Boolean(props.logicalPages),
        loading: false,
        error: '',
      }
    for (const version of new Set(
      messages.value
        .filter((m) => m.role === 'assistant' && m.citations?.length)
        .map((m) => m.review_version || 0),
    ))
      void loadCitationSource(version)
  },
)
onBeforeUnmount(() => {
  disposed = true
  for (const controller of sourceRequests) controller.abort()
})
</script>
<template>
  <div class="contract-chat">
    <div class="chat-toolbar">
      <el-select
        v-model="sessionId"
        placeholder="新的合同咨询"
        size="small"
        aria-label="选择历史会话"
        :disabled="sending"
        @change="history"
      >
        <el-option v-for="session in sessions" :key="session.id" :value="session.id" :label="session.title" />
      </el-select>
      <button class="icon-button" aria-label="新建会话" :disabled="sending" @click="newSession">
        <MessageSquarePlus :size="17" />
      </button>
    </div>
    <div ref="scrollArea" class="chat-messages">
      <el-skeleton v-if="loading" :rows="5" animated />
      <div v-else-if="!messages.length" class="chat-welcome">
        <span><Sparkles :size="24" /></span>
        <h3>查细节、问风险，逐轮完善条款</h3>
        <p>
          助手将检索当前合同的相关条款，
          <br />
          回答合同细节，并在上一版建议稿上继续修改。
        </p>
        <button
          v-for="question in [
            '合同双方是谁？付款期限如何约定？',
            '解释一下无限责任风险',
            '把违约责任上限改为合同金额的20%',
            '如果我是乙方，需要注意哪些问题？',
          ]"
          :key="question"
          @click="input = question"
        >
          {{ question }}
          <ChevronDown :size="13" />
        </button>
      </div>
      <article v-for="message in messages" :key="message.id" class="chat-message" :class="message.role">
        <div class="chat-speaker">
          {{ message.role === 'user' ? '你' : '合同助手' }}
          <span v-if="message.provider === 'mock'" class="tag-outline">Mock</span>
          <small v-if="message.review_version">v{{ message.review_version }}</small>
        </div>
        <p>{{ message.content }}</p>
        <ChatCitations
          v-if="message.role === 'assistant' && message.citations?.length"
          :citations="message.citations"
          :version="message.review_version || 0"
          :source="sourceFor(message.review_version || 0)"
          @locate="emit('locate', $event)"
          @retry="loadCitationSource(message.review_version || 0, true)"
        />
        <div v-if="message.revision" class="revision-diff">
          <div class="diff-original">
            <strong>原条款</strong>
            <p>{{ message.revision.original_clause }}</p>
          </div>
          <div class="diff-suggested">
            <strong>建议条款</strong>
            <p>{{ message.revision.suggested_clause }}</p>
            <el-button
              size="small"
              aria-label="复制建议条款"
              @click="copyClause(message.revision.suggested_clause)"
            >
              <Copy :size="14" />
              复制建议条款
            </el-button>
          </div>
          <ul>
            <li v-for="change in message.revision.changes" :key="change">{{ change }}</li>
          </ul>
          <p v-if="message.revision.reason">
            <strong>修改理由：</strong>
            {{ message.revision.reason }}
          </p>
          <small>{{ message.revision.risk_reduction }}</small>
        </div>
      </article>
      <article v-if="pending" class="chat-message user" aria-label="正在发送的问题">
        <div class="chat-speaker">你</div>
        <p>{{ pending }}</p>
      </article>
      <div v-if="sending" class="chat-thinking" role="status">
        <span></span>
        <span></span>
        <span></span>
        正在检索条款并生成回答
      </div>
    </div>
    <div v-if="error" class="chat-error" role="alert">{{ error }}</div>
    <form class="chat-composer" @submit.prevent="send">
      <el-input
        v-model="input"
        type="textarea"
        :rows="3"
        :maxlength="4000"
        placeholder="询问这份合同，或描述你想修改的条款..."
        aria-label="合同助手问题"
        resize="none"
        @keydown.ctrl.enter.prevent="send"
      />
      <div>
        <small>可追问“保留其他内容，再改为…” · Ctrl + Enter 发送</small>
        <el-button
          type="primary"
          :loading="sending"
          :disabled="!input.trim() || loading"
          native-type="submit"
        >
          <Send :size="15" />
          发送
        </el-button>
      </div>
    </form>
    <p class="chat-disclaimer">建议稿不会覆盖原合同；回答仅辅助审核，采用前请由专业法务复核。</p>
  </div>
</template>

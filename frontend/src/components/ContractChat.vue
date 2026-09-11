<script setup lang="ts">
import { nextTick, onMounted, ref, watch } from 'vue'
import { Send, MessageSquarePlus, Sparkles, Quote, ChevronDown } from 'lucide-vue-next'
import { api, errorMessage } from '../api/client'
import type { Message, Session } from '../types'
const props = defineProps<{ contractId: number; initialQuestion?: string }>(),
  emit = defineEmits<{ locate: [clause: string] }>()
const sessions = ref<Session[]>([]),
  sessionId = ref<number | null>(null),
  messages = ref<Message[]>([]),
  input = ref(''),
  loading = ref(false),
  sending = ref(false),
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
  scrollArea.value?.scrollTo({ top: scrollArea.value.scrollHeight, behavior: 'smooth' })
}
async function newSession() {
  sessionId.value = null
  messages.value = []
  input.value = ''
  error.value = ''
}
async function send() {
  const content = input.value.trim()
  if (!content || sending.value) return
  sending.value = true
  error.value = ''
  try {
    if (!sessionId.value) {
      const { data } = await api.post<Session>(`/contracts/${props.contractId}/chat/sessions`)
      sessionId.value = data.id
      sessions.value.unshift(data)
    }
    const response = await api.post<Message>(`/chat/sessions/${sessionId.value}/messages`, { content })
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
    input.value = ''
    const active = sessions.value.find((s) => s.id === sessionId.value)
    if (active) active.title = content.slice(0, 30)
    await scroll()
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    sending.value = false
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
        <h3>从原文出发，进一步询问</h3>
        <p>
          助手将检索当前合同的相关条款，
          <br />
          为你解释风险或生成修改建议。
        </p>
        <button
          v-for="question in [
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
          <span v-if="message.provider === 'mock'" class="tag-outline">MOCK</span>
          <small v-if="message.review_version">v{{ message.review_version }}</small>
        </div>
        <p>{{ message.content }}</p>
        <div v-if="message.citations.length" class="chat-citations">
          <button v-for="citation in message.citations" :key="citation" @click="emit('locate', citation)">
            <Quote :size="12" />
            {{ citation }}
          </button>
        </div>
        <div v-if="message.revision" class="revision-diff">
          <div class="diff-original">
            <strong>原条款</strong>
            <p>{{ message.revision.original_clause }}</p>
          </div>
          <div class="diff-suggested">
            <strong>建议条款</strong>
            <p>{{ message.revision.suggested_clause }}</p>
          </div>
          <ul>
            <li v-for="change in message.revision.changes" :key="change">{{ change }}</li>
          </ul>
          <small>{{ message.revision.risk_reduction }}</small>
        </div>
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
        <small>Ctrl + Enter 发送 · 原合同不会被覆盖</small>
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
    <p class="chat-disclaimer">回答仅用于辅助审核，最终结论需专业法务确认。</p>
  </div>
</template>

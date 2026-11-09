<script setup lang="ts">
import { nextTick, ref } from 'vue'
import {
  ArrowLeft,
  Bot,
  Check,
  ChevronDown,
  Copy,
  FileText,
  Link2,
  MessageSquarePlus,
  PanelRight,
  Send,
  Sparkles,
  UserRound,
} from 'lucide-vue-next'

const emit = defineEmits<{ navigate: [target: string]; notify: [message: string] }>()
const input = ref('')
const typing = ref(false)
const messages = ref([
  { role: 'user', content: '这份合同最需要优先修改的三处是什么？' },
  { role: 'assistant', content: '建议优先修改以下三处：\n1. 第五条的无限责任及责任不对等；\n2. 第六、七条的单方解除和单方变更；\n3. 第四条固定为合同总额 50% 的违约金。\n\n这三组条款分别影响责任边界、交易稳定性和违约成本，均有明确原文证据。', citations: ['第五条 · 赔偿安排', '第六条 · 合同解除', '第四条 · 违约责任'] },
  { role: 'user', content: '把第五条改成更平衡的版本，并说明修改理由。' },
  { role: 'assistant', content: '建议改为：\n\n“双方分别就其违约行为按过错程度承担责任。除故意、重大过失及依法不得限制的责任外，任一方累计赔偿责任以双方协商确定的合理上限为限。”\n\n修改后同时解决无限责任和双方责任不对等问题，并保留依法不能限制责任的例外。具体上限仍需结合合同金额、保险和交易背景确认。', citations: ['第五条 · 赔偿安排', '企业标准 · 责任上限 v3.0'], revision: true },
])

const suggestions = ['生成签署前整改清单', '对比企业标准条款', '解释风险评分 95 的构成', '列出所有缺失条款']

async function sendMessage(value = input.value) {
  if (!value.trim() || typing.value) return
  messages.value.push({ role: 'user', content: value.trim() })
  input.value = ''
  typing.value = true
  await nextTick()
  window.setTimeout(() => {
    messages.value.push({
      role: 'assistant',
      content: '已结合合同原文、9 项风险结论和采购合同标准 v3.1 生成分析。建议先确认责任上限、争议解决和不可抗力三项缺失条款，再由双方对单方权利条款进行书面修订。',
      citations: ['审核报告 · 第 2 页', '标准条款比对 · 3 项缺失'],
    })
    typing.value = false
  }, 720)
}
</script>

<template>
  <div class="chat-page">
    <section class="chat-sidebar">
      <button class="new-chat-button" type="button" @click="emit('notify', '已新建合同问答会话')"><MessageSquarePlus :size="17" />新建对话</button>
      <div class="chat-history"><p>今天</p><button class="active" type="button"><span><strong>采购合同优先修改建议</strong><small>采购合同（风险样例）</small></span></button><button type="button"><span><strong>责任上限如何设置</strong><small>技术开发与系统交付合同</small></span></button><p>昨天</p><button type="button"><span><strong>租赁合同争议解决条款</strong><small>办公场地租赁合同</small></span></button><button type="button"><span><strong>销售合同付款节点</strong><small>年度产品销售框架合同</small></span></button></div>
      <div class="chat-safety"><Sparkles :size="17" /><span><strong>回答有据可查</strong><small>AI 仅基于当前合同及企业知识库回答</small></span></div>
    </section>

    <section class="conversation-panel">
      <header class="conversation-header">
        <div><button type="button" aria-label="返回" @click="emit('navigate', 'review')"><ArrowLeft :size="18" /></button><span class="contract-mini-icon"><FileText :size="18" /></span><span><strong>采购合同（风险样例）</strong><small>SYN-PURCHASE-RISK-001 · 审核版本 v1</small></span></div>
        <div><span class="grounded-badge"><Link2 :size="14" />已连接 12 条证据</span><button class="tool-button" type="button">审核上下文 <ChevronDown :size="14" /></button><button class="icon-button light" type="button" aria-label="打开引用面板"><PanelRight :size="18" /></button></div>
      </header>

      <div class="conversation-body">
        <div class="conversation-intro"><span><Bot :size="22" /></span><h1>合同智能问答</h1><p>我已读取当前合同原文、审核结果和企业标准。你可以追问风险、比较条款或生成修改版本。</p><div><button v-for="suggestion in suggestions" :key="suggestion" type="button" @click="sendMessage(suggestion)">{{ suggestion }}</button></div></div>

        <div class="message-stream" aria-live="polite">
          <article v-for="(message, index) in messages" :key="index" :class="['message', message.role]">
            <span class="message-avatar"><UserRound v-if="message.role === 'user'" :size="17" /><Sparkles v-else :size="17" /></span>
            <div class="message-content"><div class="message-meta"><strong>{{ message.role === 'user' ? '你' : 'ContractMind AI' }}</strong><small>{{ message.role === 'user' ? '15:10' : '15:11' }}</small></div><p>{{ message.content }}</p><div v-if="message.citations" class="citation-row"><button v-for="citation in message.citations" :key="citation" type="button" @click="emit('navigate', 'review')"><FileText :size="13" />{{ citation }}</button></div><div v-if="message.revision" class="revision-card"><header><span><Check :size="14" />修订建议已生成</span><button type="button" @click="emit('notify', '修订建议已复制')"><Copy :size="14" />复制条款</button></header><div><span class="removed">- 乙方承担无限责任，甲方不承担任何责任。</span><span class="added">+ 双方按过错程度承担责任，并约定合理责任上限。</span></div></div></div>
          </article>
          <article v-if="typing" class="message assistant typing-message"><span class="message-avatar"><Sparkles :size="17" /></span><div><strong>ContractMind AI 正在检索证据</strong><span><i></i><i></i><i></i></span></div></article>
        </div>
      </div>

      <footer class="chat-composer">
        <form @submit.prevent="sendMessage()"><textarea v-model="input" rows="1" placeholder="基于当前合同提问，Enter 发送…" aria-label="合同问题" @keydown.enter.exact.prevent="sendMessage()"></textarea><div><span><Sparkles :size="14" />回答将引用合同原文</span><button type="submit" :disabled="!input.trim() || typing" aria-label="发送问题"><Send :size="17" /></button></div></form>
        <p>AI 建议仅供企业内部审核参考，重要合同结论应由专业人员确认。</p>
      </footer>
    </section>
  </div>
</template>

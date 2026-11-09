<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { MessageSquareText, Search, ArrowUpRight } from 'lucide-vue-next'
import { useRouter } from 'vue-router'
import { api } from '../api/client'
import type { Contract } from '../types'
import { useAsyncState } from '../composables/useAsyncState'
import { contractTypes } from '../utils/format'
import StatePanel from '../components/StatePanel.vue'
import ContractChat from '../components/ContractChat.vue'
import type { CitationTarget } from '../utils/chatCitations'
const router = useRouter(),
  { loading, error, execute } = useAsyncState(),
  contracts = ref<Contract[]>([]),
  selected = ref<number | null>(null),
  q = ref('')
const visible = computed(() => contracts.value.filter((c) => c.name.includes(q.value)))
async function load() {
  await execute(async () => {
    contracts.value = (
      await api.get<{ items: Contract[] }>('/contracts', { params: { status: 'COMPLETED', page_size: 100 } })
    ).data.items
    selected.value = contracts.value[0]?.id || null
  })
}
onMounted(load)
function locateCitation(target: CitationTarget) {
  if (!selected.value) return
  void router.push({
    path: `/contracts/${selected.value}`,
    query: { version: target.reviewVersion, clauseId: target.clauseId },
  })
}
</script>
<template>
  <div>
    <div class="page-heading">
      <div>
        <span class="eyebrow">YOUR CONTRACT COPILOT</span>
        <h1>AI 合同助手</h1>
        <p>围绕当前合同提问，让修改建议始终连接原文与风险依据。</p>
      </div>
      <el-button v-if="selected" @click="router.push(`/contracts/${selected}`)">
        打开审核工作台
        <ArrowUpRight :size="17" />
      </el-button>
    </div>
    <StatePanel
      :loading="loading"
      :error="error"
      :empty="!contracts.length"
      title="选择一份已审核合同开始对话"
      description="合同审核完成后，助手才能检索条款、风险及标准进行回答。"
      @retry="load"
    >
      <template #action>
        <el-button type="primary" @click="router.push('/review')">发起合同审核</el-button>
      </template>
      <div class="assistant-page">
        <aside class="assistant-conversations">
          <div class="section-heading">
            <h3>
              <MessageSquareText :size="18" />
              选择合同
            </h3>
          </div>
          <el-input v-model="q" placeholder="搜索合同" clearable aria-label="搜索助手合同">
            <template #prefix><Search :size="15" /></template>
          </el-input>
          <button
            v-for="contract in visible"
            :key="contract.id"
            class="assistant-contract"
            :class="{ active: selected === contract.id }"
            @click="selected = contract.id"
          >
            <strong>{{ contract.name }}</strong>
            <small>{{ contractTypes[contract.contract_type] }} · v{{ contract.review_version }}</small>
          </button>
        </aside>
        <section class="assistant-chat">
          <ContractChat
            v-if="selected"
            :key="selected"
            :contract-id="selected"
            :review-version="contracts.find((c) => c.id === selected)?.review_version"
            @locate="locateCitation"
          />
        </section>
      </div>
    </StatePanel>
  </div>
</template>

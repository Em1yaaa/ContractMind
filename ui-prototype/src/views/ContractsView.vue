<script setup lang="ts">
import { computed, ref } from 'vue'
import { ArrowUpDown, ChevronDown, ChevronRight, Download, FileText, Filter, Plus, Search, SlidersHorizontal } from 'lucide-vue-next'

import { contracts } from '../data'

const emit = defineEmits<{ navigate: [target: string]; notify: [message: string] }>()
const search = ref('')
const activeFilter = ref('全部合同')
const filters = ['全部合同', '待人工复核', '高风险', '本周完成']
const visible = computed(() => contracts.filter((item) => !search.value || `${item.name}${item.no}${item.party}`.includes(search.value)))
</script>

<template>
  <div class="page-stack contracts-page">
    <section class="page-title-row">
      <div><p class="eyebrow">CONTRACT PORTFOLIO</p><h1>合同中心</h1><p>集中管理合同、审核版本与人工复核状态。</p></div>
      <button class="primary-button" type="button" @click="emit('navigate', 'upload')"><Plus :size="18" />新建审核</button>
    </section>

    <section class="contract-summary-strip">
      <div><span>全部合同</span><strong>128</strong><small>本月新增 20</small></div>
      <div><span>高风险合同</span><strong class="danger-text">16</strong><small>占比 12.5%</small></div>
      <div><span>待人工复核</span><strong class="warning-text">7</strong><small>其中紧急 3 份</small></div>
      <div><span>已生成报告</span><strong>114</strong><small>覆盖率 89.1%</small></div>
    </section>

    <section class="surface-card contract-list-card">
      <div class="contract-toolbar">
        <div class="segmented-control" aria-label="合同筛选">
          <button v-for="filter in filters" :key="filter" type="button" :class="{ active: activeFilter === filter }" @click="activeFilter = filter">{{ filter }}</button>
        </div>
        <div class="toolbar-actions">
          <label class="table-search"><Search :size="16" /><span class="sr-only">搜索合同</span><input v-model="search" type="search" placeholder="搜索名称、编号、主体" /></label>
          <button class="tool-button" type="button"><Filter :size="16" />筛选<ChevronDown :size="14" /></button>
          <button class="tool-button" type="button" @click="emit('notify', '合同清单已导出')"><Download :size="16" />导出</button>
        </div>
      </div>

      <div class="data-table contract-table" role="table" aria-label="合同列表">
        <div class="data-row data-head" role="row">
          <span role="columnheader">合同信息</span><span role="columnheader">类型</span><span role="columnheader">交易相对方</span><span role="columnheader">合同金额</span><button type="button">风险评分<ArrowUpDown :size="13" /></button><span role="columnheader">审核状态</span><span role="columnheader">更新时间</span><span></span>
        </div>
        <button v-for="contract in visible" :key="contract.id" class="data-row" type="button" role="row" @click="emit('navigate', 'review')">
          <span class="table-contract" role="cell"><i><FileText :size="18" /></i><span><strong>{{ contract.name }}</strong><small>{{ contract.no }}</small></span></span>
          <span role="cell"><em class="type-pill">{{ contract.type }}</em></span>
          <span role="cell" class="truncate-cell">{{ contract.party }}</span>
          <span role="cell" class="tabular">{{ contract.amount }}</span>
          <span role="cell"><b class="score-chip" :class="contract.score >= 80 ? 'high' : contract.score >= 50 ? 'medium' : 'low'">{{ contract.score }}</b></span>
          <span role="cell"><em class="status-pill" :class="contract.status.includes('待') ? 'pending' : 'done'"><i></i>{{ contract.status }}</em></span>
          <span role="cell" class="muted-cell">{{ contract.time }}</span>
          <ChevronRight :size="17" aria-hidden="true" />
        </button>
      </div>
      <footer class="table-footer"><span>显示 1–6，共 128 份合同</span><div><button type="button" disabled>上一页</button><button class="active" type="button">1</button><button type="button">2</button><button type="button">3</button><span>…</span><button type="button">22</button><button type="button">下一页</button></div></footer>
    </section>
  </div>
</template>

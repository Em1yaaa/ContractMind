<script setup lang="ts">
import { computed, ref } from 'vue'
import {
  BookOpenCheck,
  Braces,
  Check,
  ChevronRight,
  CircleHelp,
  Clock3,
  FilePenLine,
  Filter,
  Layers3,
  MoreHorizontal,
  Plus,
  Search,
  ShieldCheck,
  Sparkles,
  X,
} from 'lucide-vue-next'

import { ruleRows, standardRows } from '../data'

const emit = defineEmits<{ notify: [message: string] }>()
const activeTab = ref<'rules' | 'standards'>('rules')
const drawerOpen = ref(false)
const selected = ref<Record<string, unknown> | null>(null)
const search = ref('')

const filteredRules = computed(() =>
  ruleRows.filter((item) => !search.value || `${item.code}${item.name}`.toLowerCase().includes(search.value.toLowerCase())),
)
const filteredStandards = computed(() =>
  standardRows.filter((item) => !search.value || `${item.code}${item.name}`.toLowerCase().includes(search.value.toLowerCase())),
)

function openDrawer(item?: Record<string, unknown>) {
  selected.value = item ?? null
  drawerOpen.value = true
}
</script>

<template>
  <div class="page-stack knowledge-page">
    <section class="page-title-row">
      <div><p class="eyebrow">POLICY & KNOWLEDGE GOVERNANCE</p><h1>规则与标准库</h1><p>把企业审核政策沉淀为可配置、可追踪、可复用的风险治理能力。</p></div>
      <button class="primary-button" type="button" @click="openDrawer()"><Plus :size="18" />{{ activeTab === 'rules' ? '新增风险规则' : '新增标准条款' }}</button>
    </section>

    <section class="knowledge-stats">
      <article><span class="metric-icon blue"><Braces :size="20" /></span><div><small>启用风险规则</small><strong>19</strong><p>规则命中与 AI 结果自动合并</p></div><em>100%</em></article>
      <article><span class="metric-icon gold"><BookOpenCheck :size="20" /></span><div><small>企业标准条款</small><strong>17</strong><p>覆盖 11 类合同目录</p></div><em>v3.1</em></article>
      <article><span class="metric-icon green"><ShieldCheck :size="20" /></span><div><small>本月有效命中</small><strong>97</strong><p>重复 canonical 风险已合并</p></div><em>+14%</em></article>
      <article><span class="metric-icon purple"><Layers3 :size="20" /></span><div><small>策略版本</small><strong>26</strong><p>每次审核记录使用版本</p></div><em>可追溯</em></article>
    </section>

    <section class="surface-card knowledge-card">
      <div class="knowledge-tabs" role="tablist"><button type="button" role="tab" :aria-selected="activeTab === 'rules'" :class="{ active: activeTab === 'rules' }" @click="activeTab = 'rules'"><Braces :size="17" />风险规则<span>19</span></button><button type="button" role="tab" :aria-selected="activeTab === 'standards'" :class="{ active: activeTab === 'standards' }" @click="activeTab = 'standards'"><BookOpenCheck :size="17" />标准条款<span>17</span></button><div></div><p><Sparkles :size="14" />规则与模型共同形成 Hybrid Finding</p></div>
      <div class="contract-toolbar knowledge-toolbar">
        <label class="table-search"><Search :size="16" /><span class="sr-only">搜索规则或条款</span><input v-model="search" type="search" :placeholder="activeTab === 'rules' ? '搜索规则名称、编码或分类' : '搜索标准名称、编码或适用范围'" /></label>
        <div><button class="tool-button" type="button"><Filter :size="16" />全部分类</button><button class="tool-button" type="button">最新版本</button></div>
      </div>

      <div v-if="activeTab === 'rules'" class="data-table knowledge-table rules-table">
        <div class="data-row data-head"><span>规则名称</span><span>分类</span><span>默认等级</span><span>识别方式</span><span>近30日命中</span><span>状态</span><span></span></div>
        <button v-for="item in filteredRules" :key="String(item.code)" class="data-row" type="button" @click="openDrawer(item)">
          <span class="rule-name"><i><Braces :size="17" /></i><span><strong>{{ item.name }}</strong><code>{{ item.code }}</code></span></span><span>{{ item.category }}</span><span><em :class="['risk-level-badge', String(item.level).toLowerCase()]">{{ item.level }}</em></span><span>{{ item.source }}</span><span class="tabular">{{ item.hits }} 次</span><span><em class="status-pill done"><i></i>已启用</em></span><MoreHorizontal :size="17" />
        </button>
      </div>

      <div v-else class="data-table knowledge-table standards-table">
        <div class="data-row data-head"><span>标准条款</span><span>适用范围</span><span>必备等级</span><span>缺失风险</span><span>版本</span><span>更新时间</span><span></span></div>
        <button v-for="item in filteredStandards" :key="String(item.code)" class="data-row" type="button" @click="openDrawer(item)">
          <span class="rule-name"><i><BookOpenCheck :size="17" /></i><span><strong>{{ item.name }}</strong><code>{{ item.code }}</code></span></span><span>{{ item.scope }}</span><span><em class="required-tag" :class="{ optional: !item.required }">{{ item.required ? '关键必备' : '企业标准项' }}</em></span><span><em :class="['risk-level-badge', String(item.level).toLowerCase()]">{{ item.level }}</em></span><span class="tabular">{{ item.version }}</span><span>{{ item.updated }}</span><ChevronRight :size="16" />
        </button>
      </div>
      <footer class="knowledge-foot"><span><Clock3 :size="14" />最近同步：今天 14:20 · 操作人 陈明</span><button type="button"><CircleHelp :size="14" />查看策略配置说明</button></footer>
    </section>

    <Transition name="drawer">
      <div v-if="drawerOpen" class="drawer-backdrop" @click.self="drawerOpen = false">
        <aside class="policy-drawer" role="dialog" aria-modal="true" aria-labelledby="drawer-title">
          <header><div><p>{{ activeTab === 'rules' ? 'RISK RULE' : 'STANDARD CLAUSE' }}</p><h2 id="drawer-title">{{ selected?.name ?? (activeTab === 'rules' ? '新增风险规则' : '新增标准条款') }}</h2></div><button type="button" aria-label="关闭" @click="drawerOpen = false"><X :size="19" /></button></header>
          <div class="drawer-body">
            <div class="drawer-status"><span><Check :size="15" /></span><div><strong>策略已启用</strong><small>新审核任务将使用当前版本</small></div><em>v3.1</em></div>
            <label><span>策略编码</span><input :value="String(selected?.code ?? 'CUSTOM_POLICY_001')" readonly /></label>
            <label><span>显示名称</span><input :value="String(selected?.name ?? '自定义风险策略')" /></label>
            <div class="drawer-fields"><label><span>默认风险等级</span><select><option>HIGH</option><option>MEDIUM</option><option>LOW</option></select></label><label><span>适用合同类型</span><select><option>全部合同</option><option>采购合同</option></select></label></div>
            <label><span>{{ activeTab === 'rules' ? '识别条件说明' : '企业标准条款' }}</span><textarea rows="5">{{ activeTab === 'rules' ? '识别合同责任范围缺少合理上限，或约定一方承担无限责任的情形。' : '除故意、重大过失及依法不得限制的责任外，任一方累计赔偿责任应设置双方认可的合理上限。' }}</textarea></label>
            <label><span>审核建议模板</span><textarea rows="4">结合合同金额、保险范围与可预见直接损失设置合理责任边界，并保留法定例外。</textarea></label>
            <div class="drawer-note"><Sparkles :size="16" /><p><strong>Hybrid Review</strong>规则命中将与 AI 语义结果按 canonical 类型合并，同时保留双方来源和原文证据。</p></div>
          </div>
          <footer><button class="secondary-button" type="button" @click="drawerOpen = false">取消</button><button class="primary-button" type="button" @click="drawerOpen = false; emit('notify', '策略草稿已保存')"><FilePenLine :size="16" />保存策略</button></footer>
        </aside>
      </div>
    </Transition>
  </div>
</template>

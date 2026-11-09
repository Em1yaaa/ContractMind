<script setup lang="ts">
import { computed, ref } from 'vue'
import {
  AlertTriangle,
  ArrowLeft,
  Bot,
  Check,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  CircleDot,
  Clock3,
  Copy,
  Download,
  Eye,
  FileDown,
  FileSearch,
  FileText,
  Focus,
  Highlighter,
  Info,
  Layers3,
  Maximize2,
  MessageSquareText,
  MoreHorizontal,
  ScanLine,
  ShieldAlert,
  Sparkles,
  Stamp,
  WandSparkles,
  ZoomIn,
  ZoomOut,
} from 'lucide-vue-next'

import { documentClauses, elements, risks, standards } from '../data'

const emit = defineEmits<{ navigate: [target: string]; notify: [message: string] }>()
const tab = ref<'risks' | 'elements' | 'standards' | 'vision' | 'report'>('risks')
const selectedRiskId = ref('risk-01')
const selectedStandard = ref(0)
const selectedVisual = ref('stamp')
const selectedRisk = computed(() => risks.find((item) => item.id === selectedRiskId.value) ?? risks[0])

const tabs = [
  { id: 'risks', label: '风险分析', count: 9, icon: ShieldAlert },
  { id: 'elements', label: '关键要素', count: 10, icon: FileSearch },
  { id: 'standards', label: '标准条款', count: 7, icon: Layers3 },
  { id: 'vision', label: '视觉审核', count: 3, icon: Eye },
  { id: 'report', label: '审核报告', count: 0, icon: FileText },
] as const

const riskCounts = { HIGH: 6, MEDIUM: 3, LOW: 0 }
</script>

<template>
  <div class="review-detail-page page-stack">
    <section class="review-titlebar">
      <div class="review-title-left">
        <button class="back-button" type="button" aria-label="返回合同中心" @click="emit('navigate', 'contracts')"><ArrowLeft :size="19" /></button>
        <div><div class="breadcrumb"><span>合同中心</span><ChevronRight :size="13" /><span>审核详情</span><ChevronRight :size="13" /><strong>v1</strong></div><h1>采购合同（风险样例）</h1><p>SYN-PURCHASE-RISK-001 · PURCHASE · 审核完成于 2026-09-12 15:08</p></div>
      </div>
      <div class="review-actions">
        <button class="version-button" type="button">审核版本 <strong>v1</strong><ChevronDown :size="15" /></button>
        <button class="secondary-button" type="button" @click="emit('navigate', 'chat')"><MessageSquareText :size="17" />咨询 AI</button>
        <button class="primary-button" type="button" @click="emit('notify', '审核报告 PDF 已生成')"><Download :size="17" />下载报告</button>
        <button class="icon-button light" type="button" aria-label="更多操作"><MoreHorizontal :size="19" /></button>
      </div>
    </section>

    <section class="review-overview-grid">
      <article class="score-overview-card">
        <div class="risk-score-ring" aria-label="风险评分95分，高风险"><div><strong>95</strong><small>/ 100</small></div></div>
        <div><span class="severity-label"><ShieldAlert :size="15" />高风险</span><h2>建议暂停签署</h2><p>需优先处理责任上限与单方权利问题</p></div>
      </article>
      <article class="distribution-card">
        <div class="mini-heading"><span>风险等级分布</span><small>共 9 项</small></div>
        <div class="distribution-bars">
          <div><span>HIGH</span><i><b style="width: 100%"></b></i><strong>6</strong></div>
          <div><span>MEDIUM</span><i><b style="width: 50%"></b></i><strong>3</strong></div>
          <div><span>LOW</span><i><b style="width: 0%"></b></i><strong>0</strong></div>
        </div>
        <p><Clock3 :size="14" />审核耗时 5分48秒 · 平均置信度 93.3%</p>
      </article>
      <article class="ai-opinion-card">
        <div class="ai-opinion-head"><span><Sparkles :size="17" /></span><div><small>AI 综合审核意见</small><strong>交易风险显著偏向乙方</strong></div><em>已关联 12 处证据</em></div>
        <p>本合同在赔偿责任、解除权、合同变更和知识产权归属方面存在系统性失衡。建议在签署前设置合理责任边界，并将单方决定机制改为双方书面确认。</p>
        <button type="button" @click="emit('navigate', 'chat')">继续追问审核结论 <ChevronRight :size="15" /></button>
      </article>
      <article class="missing-overview-card">
        <div class="mini-heading"><span>关键缺失条款</span><small>3 项</small></div>
        <div class="missing-chips"><button type="button" @click="tab = 'standards'">责任上限 <b>HIGH</b></button><button type="button" @click="tab = 'standards'">争议解决 <b>MEDIUM</b></button><button type="button" @click="tab = 'standards'">不可抗力 <b>LOW</b></button></div>
        <p><Info :size="14" />合同主体已有双方名称，信息不完整计为 PARTIAL_MATCH。</p>
      </article>
    </section>

    <section class="review-workbench">
      <article class="document-viewer">
        <header class="viewer-toolbar">
          <div><span class="doc-icon"><FileText :size="17" /></span><span><strong>合同原文</strong><small>采购合同（风险样例）.docx</small></span></div>
          <div><button type="button" aria-label="缩小"><ZoomOut :size="16" /></button><span>100%</span><button type="button" aria-label="放大"><ZoomIn :size="16" /></button><i></i><button type="button" aria-label="全屏"><Maximize2 :size="16" /></button></div>
        </header>
        <div class="page-stage">
          <div class="document-paper">
            <div class="paper-kicker">SYNTHETIC CONTRACT · PAGE 1 / 1</div>
            <h2>采购合同</h2>
            <div class="paper-meta"><span>合同编号：SYN-PURCHASE-RISK-001</span><span>合同金额：人民币100,000元</span><span>甲方：澄川智造有限公司</span><span>乙方：远岑技术有限公司</span></div>
            <p class="paper-intro">双方经平等协商，就本合同事项达成如下约定。</p>
            <button
              v-for="clause in documentClauses"
              :key="clause.no"
              type="button"
              class="paper-clause"
              :class="{ highlighted: clause.risk === selectedRiskId, risky: clause.risk }"
              @click="clause.risk && (selectedRiskId = clause.risk, tab = 'risks')"
            >
              <span>{{ clause.no }}</span><p><strong>第{{ clause.no.replace(/^0/, '') }}条 {{ clause.title }}</strong>{{ clause.text }}</p><em v-if="clause.risk"><Highlighter :size="13" />风险证据</em>
            </button>
            <div class="paper-sign"><span>甲方授权代表签字：____________</span><span>乙方授权代表签字：____________</span></div>
          </div>
          <div class="page-indicator"><button type="button" disabled>上一页</button><span><b>1</b> / 1</span><button type="button" disabled>下一页</button></div>
        </div>
      </article>

      <article class="analysis-panel">
        <div class="analysis-tabs" role="tablist" aria-label="审核结果分类">
          <button v-for="item in tabs" :key="item.id" type="button" role="tab" :aria-selected="tab === item.id" :class="{ active: tab === item.id }" @click="tab = item.id"><component :is="item.icon" :size="15" />{{ item.label }}<em v-if="item.count">{{ item.count }}</em></button>
        </div>

        <div v-if="tab === 'risks'" class="risk-analysis-pane">
          <div class="pane-heading"><div><p>CANONICAL RISK FINDINGS</p><h2>风险分析</h2></div><div class="risk-legend"><span><i class="high"></i>HIGH {{ riskCounts.HIGH }}</span><span><i class="medium"></i>MEDIUM {{ riskCounts.MEDIUM }}</span></div></div>
          <div class="risk-selector" aria-label="风险列表">
            <button v-for="(risk, index) in risks" :key="risk.id" type="button" :aria-pressed="selectedRiskId === risk.id" :class="[risk.level.toLowerCase(), { active: selectedRiskId === risk.id }]" @click="selectedRiskId = risk.id"><span>{{ String(index + 1).padStart(2, '0') }}</span><strong>{{ risk.title }}</strong><em>{{ risk.level }}</em></button>
          </div>
          <div class="selected-risk-card">
            <header><div><span :class="['risk-level-badge', selectedRisk.level.toLowerCase()]"><ShieldAlert :size="14" />{{ selectedRisk.level }}</span><h3>{{ selectedRisk.title }}</h3><code>{{ selectedRisk.canonical }}</code></div><span class="confidence"><b>{{ selectedRisk.confidence }}%</b>置信度</span></header>
            <div class="evidence-block"><div><Focus :size="16" /><span><small>原文证据 · {{ selectedRisk.clause }}</small><q>{{ selectedRisk.evidence }}</q></span></div><button type="button" aria-label="复制证据" @click="emit('notify', '风险原文已复制')"><Copy :size="15" /></button></div>
            <div class="risk-explanation-grid">
              <section><span><CircleDot :size="15" />风险原因</span><p>{{ selectedRisk.reason }}</p></section>
              <section><span><AlertTriangle :size="15" />潜在影响</span><p>{{ selectedRisk.impact }}</p></section>
            </div>
            <section class="suggestion-block"><div class="suggestion-title"><span><WandSparkles :size="15" />修改建议</span><em>AI 建议 · 需人工确认</em></div><p>{{ selectedRisk.suggestion }}</p><div><small>建议条款</small><p>{{ selectedRisk.suggestedClause }}</p><button type="button" @click="emit('notify', '建议条款已复制')"><Copy :size="14" />复制</button></div></section>
          </div>
        </div>

        <div v-else-if="tab === 'elements'" class="elements-pane result-pane">
          <div class="pane-heading"><div><p>STRUCTURED EXTRACTION</p><h2>关键要素</h2></div><span class="soft-badge"><CheckCircle2 :size="14" />10 项有原文依据</span></div>
          <div class="elements-grid">
            <article v-for="element in elements" :key="element[0]"><span>{{ element[0] }}</span><strong>{{ element[1] }}</strong><small><Check :size="12" />{{ element[2] }}</small></article>
          </div>
          <div class="normalization-note"><Sparkles :size="17" /><span><strong>结构化与归一化</strong><small>金额、日期和期限同时保留原始值与 normalized value，便于检索和比对。</small></span></div>
        </div>

        <div v-else-if="tab === 'standards'" class="standards-pane result-pane">
          <div class="pane-heading"><div><p>ENTERPRISE STANDARD</p><h2>企业标准条款比对</h2></div><span class="version-tag">采购合同标准 v3.1</span></div>
          <div class="standard-layout">
            <div class="standard-list">
              <button v-for="(item, index) in standards" :key="item.name" type="button" :class="{ active: selectedStandard === index }" @click="selectedStandard = index"><span><strong>{{ item.name }}</strong><small>{{ item.risk }}</small></span><em :class="item.status.toLowerCase()">{{ item.status }}</em><ChevronRight :size="15" /></button>
            </div>
            <div class="comparison-card">
              <header><div><span>条款差异分析</span><h3>{{ standards[selectedStandard].name }}</h3></div><div class="similarity"><b>{{ standards[selectedStandard].score }}%</b><small>匹配度</small></div></header>
              <section class="standard-text"><span>企业标准</span><p>{{ standards[selectedStandard].standard }}</p></section>
              <section class="actual-text"><span>合同现状</span><p>{{ standards[selectedStandard].actual }}</p></section>
              <div class="comparison-conclusion"><AlertTriangle :size="16" /><span><strong>{{ standards[selectedStandard].status }}</strong><small>建议由法务人员结合交易背景确认并补充条款。</small></span></div>
            </div>
          </div>
        </div>

        <div v-else-if="tab === 'vision'" class="vision-pane result-pane">
          <div class="pane-heading"><div><p>VISUAL ASSISTANCE</p><h2>OCR / 印章 / 签名辅助检查</h2></div><span class="soft-badge"><ScanLine :size="14" />3 个候选区域</span></div>
          <div class="vision-layout">
            <div class="scan-preview">
              <div class="scan-sheet"><h3>采购合同</h3><i v-for="line in 13" :key="line"></i><span class="stamp-mark">合同章</span><span class="sign-mark">陈 明</span><button class="vision-box stamp" :class="{ active: selectedVisual === 'stamp' }" type="button" aria-label="印章候选" @click="selectedVisual = 'stamp'"><em>印章候选 · 92%</em></button><button class="vision-box signature" :class="{ active: selectedVisual === 'signature' }" type="button" aria-label="签名候选" @click="selectedVisual = 'signature'"><em>签名候选 · 84%</em></button></div>
            </div>
            <div class="vision-findings">
              <button type="button" :class="{ active: selectedVisual === 'stamp' }" @click="selectedVisual = 'stamp'"><span class="vision-icon red"><Stamp :size="18" /></span><span><strong>红色印章候选</strong><small>签署区 · 第 1 页</small></span><em>92%</em></button>
              <button type="button" :class="{ active: selectedVisual === 'signature' }" @click="selectedVisual = 'signature'"><span class="vision-icon blue"><Focus :size="18" /></span><span><strong>手写签名候选</strong><small>乙方授权代表 · 第 1 页</small></span><em>84%</em></button>
              <button type="button"><span class="vision-icon amber"><FileSearch :size="18" /></span><span><strong>签署日期已识别</strong><small>2026-09-01 · OCR</small></span><em>96%</em></button>
              <div class="vision-disclaimer"><Info :size="15" /><p><strong>辅助核验边界</strong>视觉模块仅定位候选区域，不判断印章真伪或签名身份，最终结论需人工核验。</p></div>
            </div>
          </div>
        </div>

        <div v-else class="report-pane result-pane">
          <div class="pane-heading"><div><p>AUDIT REPORT</p><h2>审核报告</h2></div><button class="primary-button compact" type="button" @click="emit('notify', '审核报告 PDF 已下载')"><FileDown :size="16" />下载 PDF</button></div>
          <div class="report-preview">
            <aside><span class="report-logo"><Sparkles :size="19" /></span><strong>ContractMind</strong><small>企业合同智能审核报告</small><i></i><p>报告编号<br /><b>CM-R-20260912-001</b></p><p>审核版本<br /><b>v1 · 2026-09-12</b></p></aside>
            <main><span class="report-status">HIGH RISK · 95</span><h3>采购合同智能审核报告</h3><p>本报告基于合同原文、企业风险规则与标准条款生成，所有风险结论均可回溯至对应证据。</p><div class="report-stat-row"><span><b>9</b>风险项</span><span><b>3</b>缺失项</span><span><b>10</b>关键要素</span></div><section><strong>综合审核意见</strong><p>合同在责任承担、单方权利和知识产权方面存在显著失衡，建议完成重点条款修订后再行签署。</p></section><footer><span>生成模型：Qwen + Hybrid Risk Engine</span><span>第 1 / 8 页</span></footer></main>
          </div>
          <div class="report-actions"><button type="button" @click="emit('notify', '已打开打印预览')"><FileText :size="16" />打印预览</button><button type="button" @click="emit('notify', '报告分享链接已复制')"><Copy :size="16" />复制分享链接</button><button type="button" @click="emit('navigate', 'chat')"><Bot :size="16" />基于报告提问</button></div>
        </div>
      </article>
    </section>
  </div>
</template>

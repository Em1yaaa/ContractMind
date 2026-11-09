<script setup lang="ts">
import {
  ArrowRight,
  Bot,
  Braces,
  CheckCircle2,
  ChevronRight,
  Clock3,
  Eye,
  FileCheck2,
  FileText,
  Fingerprint,
  Gauge,
  Layers3,
  Scale,
  ScanLine,
  ShieldAlert,
  Sparkles,
  UploadCloud,
} from 'lucide-vue-next'

import { contracts } from '../data'

const emit = defineEmits<{ navigate: [target: string] }>()

const kpis = [
  { label: '本月审核合同', value: '128', trend: '+18.6%', detail: '较上月新增 20 份', icon: FileCheck2, tone: 'blue' },
  { label: '发现高风险项', value: '31', trend: '需关注', detail: '7 项等待人工复核', icon: ShieldAlert, tone: 'red' },
  { label: '平均审核耗时', value: '5:48', trend: '-21%', detail: '较上月缩短 1:32', icon: Clock3, tone: 'green' },
  { label: '标准条款覆盖率', value: '97.3%', trend: '+2.4%', detail: '17 项企业标准启用', icon: Gauge, tone: 'gold' },
]

const pipeline = [
  { label: '文档解析', sub: '结构与版面', icon: FileText, status: '完成' },
  { label: 'OCR / 视觉', sub: '印章与签署', icon: ScanLine, status: '完成' },
  { label: '语义分析', sub: 'Qwen 推理', icon: Sparkles, status: '完成' },
  { label: '规则匹配', sub: '19 条策略', icon: Braces, status: '完成' },
  { label: '标准比对', sub: '17 项标准', icon: Scale, status: '完成' },
  { label: '综合报告', sub: '证据可追溯', icon: FileCheck2, status: '就绪' },
]

const bars = [
  { name: '责任与赔偿', value: 31, width: 86, tone: 'danger' },
  { name: '权利义务失衡', value: 24, width: 68, tone: 'danger' },
  { name: '付款与结算', value: 19, width: 52, tone: 'warning' },
  { name: '知识产权', value: 14, width: 39, tone: 'warning' },
  { name: '保密与数据', value: 9, width: 25, tone: 'safe' },
]
</script>

<template>
  <div class="dashboard page-stack">
    <section class="welcome-row">
      <div>
        <p class="eyebrow">FRIDAY · 12 SEPTEMBER</p>
        <h1>下午好，陈明</h1>
        <p>今天有 <strong>7 份合同</strong>等待人工复核，最高风险合同评分为 <strong class="danger-text">95</strong>。</p>
      </div>
      <button class="primary-button" type="button" @click="emit('navigate', 'upload')"><UploadCloud :size="18" />发起智能审核</button>
    </section>

    <section class="kpi-grid" aria-label="审核指标">
      <article v-for="item in kpis" :key="item.label" class="metric-card">
        <div class="metric-card-head"><span :class="['metric-icon', item.tone]"><component :is="item.icon" :size="20" /></span><span class="metric-trend">{{ item.trend }}</span></div>
        <strong class="metric-value">{{ item.value }}</strong>
        <h2>{{ item.label }}</h2>
        <p>{{ item.detail }}</p>
      </article>
    </section>

    <section class="dashboard-feature-grid">
      <article class="intelligence-card">
        <div class="section-heading inverted">
          <div><span>HYBRID INTELLIGENCE</span><h2>五重能力协同，结论直达原文</h2></div>
          <button type="button" @click="emit('navigate', 'review')">查看审核样例 <ArrowRight :size="16" /></button>
        </div>
        <div class="intelligence-orbit" aria-label="核心技术能力">
          <div class="orbit-core"><span><Fingerprint :size="25" /></span><strong>可信审核中枢</strong><small>Evidence First</small></div>
          <div class="capability c1"><Bot :size="18" /><span><strong>大模型语义分析</strong><small>理解复杂权利义务</small></span></div>
          <div class="capability c2"><Braces :size="18" /><span><strong>确定性规则引擎</strong><small>关键政策稳定命中</small></span></div>
          <div class="capability c3"><Scale :size="18" /><span><strong>企业标准条款库</strong><small>逐项差异与缺失检测</small></span></div>
          <div class="capability c4"><ScanLine :size="18" /><span><strong>OCR 文档解析</strong><small>扫描原件精准还原</small></span></div>
          <div class="capability c5"><Eye :size="18" /><span><strong>计算机视觉</strong><small>印章签名辅助定位</small></span></div>
        </div>
        <div class="intelligence-foot"><span><span class="status-dot"></span>引擎状态正常</span><span>最近一次审核 15:08 完成</span><span>平均置信度 93.6%</span></div>
      </article>

      <article class="risk-radar-card surface-card">
        <div class="section-heading"><div><span>RISK LANDSCAPE</span><h2>本月风险构成</h2></div><button class="text-button" type="button">全部风险 <ChevronRight :size="16" /></button></div>
        <div class="risk-total"><div><strong>97</strong><span>项有效风险</span></div><p><b>31</b> 项高风险<br />集中在责任与赔偿条款</p></div>
        <div class="bar-list">
          <div v-for="bar in bars" :key="bar.name" class="bar-row">
            <span>{{ bar.name }}</span><div><i :class="bar.tone" :style="{ width: `${bar.width}%` }"></i></div><strong>{{ bar.value }}</strong>
          </div>
        </div>
        <p class="chart-note"><Layers3 :size="15" />分类来自 canonical risk taxonomy，重复风险已合并。</p>
      </article>
    </section>

    <section class="pipeline-card surface-card">
      <div class="section-heading"><div><span>REVIEW PIPELINE</span><h2>一份合同如何形成可解释结论</h2></div><span class="soft-badge"><CheckCircle2 :size="14" />全链路可追溯</span></div>
      <div class="pipeline-track">
        <template v-for="(item, index) in pipeline" :key="item.label">
          <div class="pipeline-step">
            <span><component :is="item.icon" :size="19" /></span>
            <div><strong>{{ item.label }}</strong><small>{{ item.sub }}</small></div>
            <em>{{ item.status }}</em>
          </div>
          <ChevronRight v-if="index < pipeline.length - 1" class="pipeline-arrow" :size="18" aria-hidden="true" />
        </template>
      </div>
    </section>

    <section class="dashboard-bottom-grid">
      <article class="surface-card recent-card">
        <div class="section-heading"><div><span>RECENT REVIEWS</span><h2>最近审核</h2></div><button class="text-button" type="button" @click="emit('navigate', 'contracts')">进入合同中心 <ChevronRight :size="16" /></button></div>
        <div class="recent-table">
          <button v-for="contract in contracts.slice(0, 4)" :key="contract.id" type="button" @click="emit('navigate', 'review')">
            <span class="doc-type"><FileText :size="17" /></span>
            <span class="contract-name"><strong>{{ contract.name }}</strong><small>{{ contract.no }} · {{ contract.party }}</small></span>
            <span class="type-pill">{{ contract.type }}</span>
            <span class="score-label" :class="contract.score >= 80 ? 'high' : contract.score >= 50 ? 'medium' : 'low'"><b>{{ contract.score }}</b><small>风险分</small></span>
            <span class="review-status"><i></i>{{ contract.status }}</span>
            <span class="row-time">{{ contract.time }}</span>
            <ChevronRight :size="17" />
          </button>
        </div>
      </article>

      <article class="surface-card queue-card">
        <div class="section-heading"><div><span>HUMAN REVIEW</span><h2>复核任务</h2></div><span class="count-badge">7</span></div>
        <div class="queue-item urgent"><span>01</span><div><strong>责任上限条款缺失</strong><small>采购合同（风险样例）</small></div><em>高风险</em></div>
        <div class="queue-item"><span>02</span><div><strong>主体信息需补全</strong><small>技术开发与系统交付合同</small></div><em>待确认</em></div>
        <div class="queue-item"><span>03</span><div><strong>印章位置辅助核验</strong><small>工业备件采购合同</small></div><em>视觉项</em></div>
        <button class="secondary-button queue-action" type="button" @click="emit('navigate', 'review')">开始复核 <ArrowRight :size="16" /></button>
      </article>
    </section>
  </div>
</template>

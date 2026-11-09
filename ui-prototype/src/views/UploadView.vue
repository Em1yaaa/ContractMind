<script setup lang="ts">
import { computed, ref } from 'vue'
import {
  ArrowRight,
  Check,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  CircleCheck,
  FileImage,
  FileText,
  GripVertical,
  ImagePlus,
  Info,
  Layers3,
  LockKeyhole,
  RotateCcw,
  ScanLine,
  ShieldCheck,
  Sparkles,
  Trash2,
  UploadCloud,
  X,
} from 'lucide-vue-next'

const emit = defineEmits<{ navigate: [target: string]; notify: [message: string] }>()
const mode = ref<'document' | 'images'>('document')
const fileReady = ref(true)
const reviewing = ref(false)
const completed = ref(false)
const progress = ref(0)
const dragging = ref<number | null>(null)

const imagePages = ref([
  { name: 'IMG_20260912_001.jpg', size: '2.8 MB', page: 1 },
  { name: 'IMG_20260912_002.jpg', size: '3.1 MB', page: 2 },
  { name: 'IMG_20260912_003.jpg', size: '2.6 MB', page: 3 },
])

const selectedName = computed(() => (mode.value === 'document' ? '采购合同（风险样例）.docx' : `${imagePages.value.length} 张合同原件`))

function startReview() {
  reviewing.value = true
  progress.value = 12
  const timer = window.setInterval(() => {
    progress.value += 17
    if (progress.value >= 100) {
      progress.value = 100
      reviewing.value = false
      completed.value = true
      window.clearInterval(timer)
    }
  }, 180)
}

function removePage(index: number) {
  imagePages.value.splice(index, 1)
  imagePages.value.forEach((item, page) => (item.page = page + 1))
}

function movePage(index: number, offset: number) {
  const target = index + offset
  if (target < 0 || target >= imagePages.value.length) return
  const [page] = imagePages.value.splice(index, 1)
  imagePages.value.splice(target, 0, page)
  imagePages.value.forEach((item, pageIndex) => (item.page = pageIndex + 1))
}

function dropPage(target: number) {
  if (dragging.value === null || dragging.value === target) return
  const [page] = imagePages.value.splice(dragging.value, 1)
  imagePages.value.splice(target, 0, page)
  imagePages.value.forEach((item, pageIndex) => (item.page = pageIndex + 1))
  dragging.value = null
  emit('notify', '合同图片页序已更新')
}
</script>

<template>
  <div class="page-stack upload-page">
    <section class="page-title-row">
      <div><p class="eyebrow">NEW INTELLIGENT REVIEW</p><h1>合同智能审核</h1><p>上传合同后，系统将编排语义、规则、标准条款与视觉能力生成可解释结果。</p></div>
      <div class="security-note"><LockKeyhole :size="16" /><span><strong>企业数据隔离</strong><small>文件仅在当前空间内处理</small></span></div>
    </section>

    <section class="upload-layout">
      <div class="upload-main surface-card">
        <div class="upload-mode-tabs" role="tablist" aria-label="上传类型">
          <button type="button" role="tab" :aria-selected="mode === 'document'" :class="{ active: mode === 'document' }" @click="mode = 'document'"><FileText :size="18" /><span><strong>文档文件</strong><small>DOCX · PDF</small></span></button>
          <button type="button" role="tab" :aria-selected="mode === 'images'" :class="{ active: mode === 'images' }" @click="mode = 'images'"><FileImage :size="18" /><span><strong>合同照片</strong><small>多张图片自动排序</small></span></button>
        </div>

        <div v-if="mode === 'document'" class="drop-zone" :class="{ ready: fileReady }">
          <div class="drop-visual"><UploadCloud :size="26" /><i></i><i></i></div>
          <template v-if="fileReady">
            <span class="ready-check"><Check :size="14" /></span>
            <h2>采购合同（风险样例）.docx</h2>
            <p>186 KB · 9 个正文条款 · 文件结构完整</p>
            <div class="file-actions"><button type="button" @click="emit('notify', '已重新选择演示文件')"><RotateCcw :size="15" />重新选择</button><button type="button" @click="fileReady = false"><Trash2 :size="15" />移除</button></div>
          </template>
          <template v-else>
            <h2>拖放合同到这里，或点击选择文件</h2>
            <p>支持 DOCX、PDF，单个文件最大 50 MB</p>
            <button class="secondary-button" type="button" @click="fileReady = true">选择合同文件</button>
          </template>
        </div>

        <div v-else class="image-upload-panel">
          <div class="image-panel-head"><div><h2>已识别 {{ imagePages.length }} 张合同原件</h2><p>按文件名自然排序，可拖动或使用按钮调整页序。</p></div><button class="secondary-button" type="button" @click="emit('notify', '已打开图片选择器')"><ImagePlus :size="16" />继续添加</button></div>
          <div class="page-strip">
            <article
              v-for="(image, index) in imagePages"
              :key="image.name"
              class="page-thumbnail"
              :class="{ dragging: dragging === index }"
              draggable="true"
              @dragstart="dragging = index"
              @dragend="dragging = null"
              @dragover.prevent
              @drop="dropPage(index)"
            >
              <div class="fake-scan"><span>采购合同</span><i v-for="line in 7" :key="line"></i><b v-if="index === 2">印</b></div>
              <div class="page-order">
                <GripVertical :size="15" /><span>第 {{ image.page }} 页</span>
                <button type="button" :disabled="index === 0" :aria-label="`将第${image.page}页前移`" @click="movePage(index, -1)"><ChevronLeft :size="13" /></button>
                <button type="button" :disabled="index === imagePages.length - 1" :aria-label="`将第${image.page}页后移`" @click="movePage(index, 1)"><ChevronRight :size="13" /></button>
                <button type="button" :aria-label="`删除第${image.page}页`" @click="removePage(index)"><X :size="14" /></button>
              </div>
              <small>{{ image.name }}</small>
            </article>
          </div>
          <div class="order-notice"><Layers3 :size="17" /><span><strong>页序将在审核前锁定</strong><small>系统将按左至右顺序合并为一份 PDF，避免合同语义错位。</small></span></div>
        </div>

        <div class="review-options">
          <div class="option-heading"><div><h2>审核配置</h2><p>已根据采购合同场景预设</p></div><button type="button">高级选项 <ChevronDown :size="15" /></button></div>
          <div class="option-grid">
            <label><span><ShieldCheck :size="17" /><b>风险规则库</b></span><small>19 条企业风险策略</small><input type="checkbox" checked /><i></i></label>
            <label><span><Sparkles :size="17" /><b>大模型语义审核</b></span><small>复杂权利义务分析</small><input type="checkbox" checked /><i></i></label>
            <label><span><ScanLine :size="17" /><b>视觉辅助检查</b></span><small>印章、签名与空白区域</small><input type="checkbox" checked /><i></i></label>
          </div>
        </div>

        <div class="upload-submit-row">
          <div><Info :size="16" /><span>当前文件将按 <strong>采购合同标准 v3.1</strong> 进行比对</span></div>
          <button class="primary-button" type="button" :disabled="reviewing || (!fileReady && mode === 'document')" @click="startReview"><Sparkles :size="18" />{{ reviewing ? `智能审核中 ${progress}%` : '开始智能审核' }}<ArrowRight v-if="!reviewing" :size="17" /></button>
        </div>
        <div v-if="reviewing" class="upload-progress" role="progressbar" :aria-valuenow="progress" aria-valuemin="0" aria-valuemax="100"><span :style="{ width: `${progress}%` }"></span></div>
      </div>

      <aside class="orchestration-panel">
        <div class="orchestration-head"><span><Sparkles :size="18" /></span><div><p>AI ORCHESTRATION</p><h2>审核流程预览</h2></div></div>
        <p class="orchestration-intro">系统将保留每个阶段的证据、耗时与处理状态。</p>
        <ol class="orchestration-steps">
          <li class="done"><span><Check :size="14" /></span><div><strong>文件安全检查</strong><small>格式、大小与文件签名</small></div><em>已完成</em></li>
          <li class="active"><span>02</span><div><strong>文档解析与 OCR</strong><small>段落、表格、页坐标</small></div><em>约 32 秒</em></li>
          <li><span>03</span><div><strong>合同类型与要素</strong><small>类型、主体、金额、日期</small></div><em>约 28 秒</em></li>
          <li><span>04</span><div><strong>混合风险识别</strong><small>规则引擎 + 语义分析</small></div><em>约 3 分钟</em></li>
          <li><span>05</span><div><strong>标准条款比对</strong><small>差异、缺失与改写建议</small></div><em>约 1 分钟</em></li>
          <li><span>06</span><div><strong>综合报告生成</strong><small>证据索引与 PDF 报告</small></div><em>约 40 秒</em></li>
        </ol>
        <div class="estimate-card"><span><strong>预计完成时间</strong><small>{{ selectedName }}</small></span><b>约 5–6 分钟</b></div>
      </aside>
    </section>

    <div v-if="completed" class="modal-backdrop" role="presentation" @click.self="completed = false">
      <section class="success-modal" role="dialog" aria-modal="true" aria-labelledby="success-title">
        <button class="modal-close" type="button" aria-label="关闭" @click="completed = false"><X :size="18" /></button>
        <span class="success-icon"><CircleCheck :size="28" /></span>
        <p class="eyebrow">REVIEW COMPLETE</p><h2 id="success-title">审核结果已生成</h2>
        <p>识别到 9 项风险，其中 6 项为高风险。所有结论均已关联合同原文证据。</p>
        <div class="modal-score"><span><small>风险评分</small><strong>95</strong></span><span><small>标准差异</small><strong>6</strong></span><span><small>总耗时</small><strong>5:48</strong></span></div>
        <button class="primary-button" type="button" @click="emit('navigate', 'review')">查看可解释审核结果 <ArrowRight :size="17" /></button>
      </section>
    </div>
  </div>
</template>

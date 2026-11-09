<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { ChevronLeft, ChevronRight, ZoomIn, ZoomOut, FileText, ScanLine, Download } from 'lucide-vue-next'
import { ElMessage } from 'element-plus'
import { api, download, errorMessage } from '../api/client'
import type { Clause, ContractPage, FocusTarget, VisualFinding } from '../types'
import VisualOverlay from './VisualOverlay.vue'
const props = defineProps<{
  contractId: number
  originalFilename: string
  pages: ContractPage[]
  clauses: Clause[]
  visuals: VisualFinding[]
  focus: FocusTarget | null
}>()
const emit = defineEmits<{ selectVisual: [finding: VisualFinding] }>()
const pageIndex = ref(0),
  zoom = ref(100),
  showOcr = ref(true),
  showVisual = ref(true),
  textMode = ref(false),
  imageUrl = ref(''),
  imageLoading = ref(false),
  imageError = ref(''),
  viewport = ref<HTMLElement>()
const page = computed(() => props.pages[pageIndex.value]),
  currentVisuals = computed(() => props.visuals.filter((v) => v.page_number === page.value?.page_number)),
  pageClauses = computed(() =>
    props.clauses.filter(
      (c) => page.value && c.page_start <= page.value.page_number && c.page_end >= page.value.page_number,
    ),
  )
let requestNumber = 0
async function loadImage() {
  const id = ++requestNumber
  if (imageUrl.value) URL.revokeObjectURL(imageUrl.value)
  imageUrl.value = ''
  imageError.value = ''
  if (!page.value?.image_path) return
  imageLoading.value = true
  try {
    const { data } = await api.get(`/contracts/${props.contractId}/pages/${page.value.id}/image`, {
      responseType: 'blob',
    })
    if (id === requestNumber) imageUrl.value = URL.createObjectURL(data)
  } catch (e) {
    if (id === requestNumber) imageError.value = errorMessage(e)
  } finally {
    if (id === requestNumber) imageLoading.value = false
  }
}
function parts(text: string) {
  const evidence = props.focus?.evidence
  if (!evidence || !text.includes(evidence)) return [{ text, mark: false }]
  const index = text.indexOf(evidence)
  return [
    { text: text.slice(0, index), mark: false },
    { text: evidence, mark: true },
    { text: text.slice(index + evidence.length), mark: false },
  ]
}
async function scrollToFocus() {
  await nextTick()
  const target = props.focus
  if (!target) return
  const clauses = viewport.value?.querySelectorAll('[data-clause]')
  const element = Array.from(clauses || []).find((item) =>
    target.clauseId
      ? item.getAttribute('data-clause-id') === String(target.clauseId)
      : item.getAttribute('data-clause') === target.clause,
  )
  const selected = element || viewport.value?.querySelector('.selected-region')
  selected?.scrollIntoView({
    block: 'center',
    behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth',
  })
}
watch(
  () => props.focus,
  async (focus) => {
    if (!focus) return
    const index = props.pages.findIndex((p) => p.page_number === focus.page)
    if (index >= 0) pageIndex.value = index
    else if (focus.clause) {
      const clause = props.clauses.find((c) => c.clause_number === focus.clause)
      const next = props.pages.findIndex((p) => p.page_number === clause?.page_start)
      if (next >= 0) pageIndex.value = next
    }
    await scrollToFocus()
  },
  { deep: true },
)
watch(() => page.value?.id, loadImage, { immediate: true })
watch(
  () => props.pages.length,
  () => {
    if (pageIndex.value >= props.pages.length) pageIndex.value = 0
  },
)
onBeforeUnmount(() => {
  requestNumber++
  if (imageUrl.value) URL.revokeObjectURL(imageUrl.value)
})
async function original() {
  try {
    await download(`/contracts/${props.contractId}/file`, props.originalFilename)
  } catch (e) {
    ElMessage.error(errorMessage(e))
  }
}
</script>
<template>
  <section class="contract-viewer">
    <div class="viewer-toolbar">
      <div>
        <FileText :size="17" />
        <strong>合同原文</strong>
        <span v-if="page" class="tag-outline">
          {{
            page.extraction_method === 'DOCX_LOGICAL'
              ? 'Word 逻辑分页'
              : page.extraction_method.startsWith('OCR')
                ? 'OCR 扫描件'
                : '电子 PDF'
          }}
        </span>
      </div>
      <button class="icon-button" aria-label="下载合同原件" @click="original"><Download :size="16" /></button>
    </div>
    <div class="viewer-controls">
      <div class="page-control">
        <button class="icon-button" aria-label="上一页" :disabled="pageIndex === 0" @click="pageIndex--">
          <ChevronLeft :size="17" />
        </button>
        <span>
          {{ pageIndex + 1 }}
          <i>/</i>
          {{ pages.length || 1 }}
        </span>
        <button
          class="icon-button"
          aria-label="下一页"
          :disabled="pageIndex >= pages.length - 1"
          @click="pageIndex++"
        >
          <ChevronRight :size="17" />
        </button>
      </div>
      <div v-if="page?.image_path" class="zoom-control">
        <button class="icon-button" aria-label="缩小页面" :disabled="zoom <= 60" @click="zoom -= 20">
          <ZoomOut :size="16" />
        </button>
        <span>{{ zoom }}%</span>
        <button class="icon-button" aria-label="放大页面" :disabled="zoom >= 200" @click="zoom += 20">
          <ZoomIn :size="16" />
        </button>
      </div>
      <el-switch
        v-if="page?.image_path"
        v-model="textMode"
        size="small"
        active-text="文本"
        aria-label="切换文本模式"
      />
    </div>
    <div v-if="page?.image_path && !textMode" class="overlay-controls">
      <ScanLine :size="14" />
      <el-checkbox v-model="showOcr">OCR 文本框</el-checkbox>
      <el-checkbox v-model="showVisual">印章 / 签名候选</el-checkbox>
    </div>
    <div ref="viewport" class="document-viewport">
      <el-skeleton v-if="imageLoading && !textMode" :rows="12" animated />
      <div v-else-if="imageError && !textMode" class="state-panel" role="alert">
        <p>{{ imageError }}</p>
        <el-button @click="loadImage">重新加载原文</el-button>
        <el-button text @click="textMode = true">查看已解析文本</el-button>
      </div>
      <div
        v-else-if="page?.image_path && !textMode && imageUrl"
        class="page-image"
        :style="{ width: `${zoom}%` }"
      >
        <img :src="imageUrl" :alt="`合同第${page.page_number}页原文`" @load="scrollToFocus" />
        <VisualOverlay
          :width="page.width"
          :height="page.height"
          :blocks="page.blocks"
          :visuals="currentVisuals"
          :show-ocr="showOcr"
          :show-visual="showVisual"
          :selected-box="focus?.page === page.page_number ? focus.bbox : null"
          :selected-visual="focus?.visualId"
          @select="emit('selectVisual', $event)"
        />
      </div>
      <article v-else-if="page" class="document-text">
        <div class="document-label">
          {{
            page.extraction_method === 'DOCX_LOGICAL'
              ? 'WORD DOCUMENT / 逻辑分页'
              : 'EXTRACTED TEXT / 已解析原文'
          }}
        </div>
        <template v-if="pageClauses.length">
          <section
            v-for="clause in pageClauses"
            :key="clause.id"
            :data-clause="clause.clause_number"
            :data-clause-id="clause.id"
            :class="[
              'text-clause',
              {
                active: focus?.clauseId
                  ? focus.clauseId === clause.id
                  : focus?.clause === clause.clause_number,
              },
            ]"
          >
            <template v-for="(part, index) in parts(clause.clause_text)" :key="index">
              <mark v-if="part.mark">{{ part.text }}</mark>
              <span v-else>{{ part.text }}</span>
            </template>
          </section>
        </template>
        <template v-else>
          <p v-for="(block, index) in page.blocks" :key="index" class="text-clause">
            <template v-for="(part, j) in parts(block.text)" :key="j">
              <mark v-if="part.mark">{{ part.text }}</mark>
              <span v-else>{{ part.text }}</span>
            </template>
          </p>
        </template>
        <p class="document-end">— 原文内容结束 —</p>
      </article>
      <div v-else class="state-panel">
        <FileText :size="36" />
        <p>解析完成后，合同原文会显示在这里。</p>
      </div>
    </div>
    <div class="viewer-footer">
      <span>证据定位基于当前解析版本</span>
      <span>
        {{
          page?.extraction_method === 'DOCX_LOGICAL'
            ? '逻辑页码，非 Word 打印页码'
            : `${page?.width || 0} × ${page?.height || 0} px`
        }}
      </span>
    </div>
  </section>
</template>

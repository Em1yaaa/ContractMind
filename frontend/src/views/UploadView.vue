<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import {
  ArrowDown,
  ArrowRight,
  ArrowUp,
  FileText,
  Images,
  ListOrdered,
  LoaderCircle,
  Plus,
  ScanLine,
  ShieldCheck,
  Sparkles,
  UploadCloud,
  X,
} from 'lucide-vue-next'
import { api, errorMessage } from '../api/client'
import ReviewProgress from '../components/ReviewProgress.vue'
import { useSystemStore } from '../stores/system'
import type { Contract, ReviewTask } from '../types'
import { contractTypes, sizeLabel } from '../utils/format'

interface SelectedUpload {
  id: string
  file: File
  extension: string
  previewUrl?: string
}

const router = useRouter()
const system = useSystemStore()
const fileInput = ref<HTMLInputElement>()
const selectedFiles = ref<SelectedUpload[]>([])
const dragging = ref(false)
const uploading = ref(false)
const uploadPercent = ref(0)
const error = ref('')
const contract = ref<Contract | null>(null)
const task = ref<ReviewTask | null>(null)
const demos = ref<{ filename: string; label: string; kind: string }[]>([])
const meta = ref({
  name: '',
  partner_name: '',
  amount: '',
  contract_type: 'PURCHASE',
  business_context: '',
})
const typeOptions = Object.entries(contractTypes).filter(
  ([value]) => value !== 'ALL' && value !== 'OTHER',
)
const filenameCollator = new Intl.Collator('zh-CN', { numeric: true, sensitivity: 'base' })
let poll: ReturnType<typeof setTimeout> | undefined
let stopped = false
let selectionId = 0

const imageExtensions = new Set(['png', 'jpg', 'jpeg'])
const totalSize = computed(() => selectedFiles.value.reduce((sum, item) => sum + item.file.size, 0))
const isImageBatch = computed(
  () => selectedFiles.value.length > 0 && selectedFiles.value.every((item) => imageExtensions.has(item.extension)),
)
const maxFileSizeMb = computed(() => system.status?.settings.max_upload_size_mb || 30)
const maxImageCount = computed(() => system.status?.settings.max_image_upload_count || 50)
const maxBatchSizeMb = computed(() => system.status?.settings.max_image_batch_size_mb || 100)

function extensionOf(file: File) {
  return file.name.split('.').pop()?.toLowerCase() || ''
}

function release(item: SelectedUpload) {
  if (item.previewUrl) URL.revokeObjectURL(item.previewUrl)
}

function clearSelection() {
  selectedFiles.value.forEach(release)
  selectedFiles.value = []
  contract.value = null
  task.value = null
}

function asSelected(file: File): SelectedUpload {
  const extension = extensionOf(file)
  return {
    id: `upload-${++selectionId}`,
    file,
    extension,
    previewUrl: imageExtensions.has(extension) ? URL.createObjectURL(file) : undefined,
  }
}

function selectFiles(values: File[]) {
  error.value = ''
  if (!values.length) return

  const allowed = new Set(['pdf', 'docx', ...imageExtensions])
  const invalid = values.find((value) => !allowed.has(extensionOf(value)))
  if (invalid) {
    error.value = `“${invalid.name}”格式不支持，请选择 PDF、DOCX、PNG 或 JPG 文件`
    return
  }
  const oversized = values.find((value) => value.size > maxFileSizeMb.value * 1024 * 1024)
  if (oversized) {
    error.value = `“${oversized.name}”超过单文件 ${maxFileSizeMb.value} MB 上限`
    return
  }

  const allImages = values.every((value) => imageExtensions.has(extensionOf(value)))
  if (values.length > 1 && !allImages) {
    error.value = 'PDF 或 DOCX 需要单独上传；批量上传仅支持合同图片'
    return
  }

  if (!allImages) {
    clearSelection()
    selectedFiles.value = [asSelected(values[0])]
    return
  }

  const existing = isImageBatch.value ? selectedFiles.value : []
  const existingKeys = new Set(
    existing.map((item) => `${item.file.name}\u0000${item.file.size}\u0000${item.file.lastModified}`),
  )
  const additions = values
    .filter((value) => !existingKeys.has(`${value.name}\u0000${value.size}\u0000${value.lastModified}`))
    .sort((left, right) => filenameCollator.compare(left.name, right.name))

  const combinedCount = existing.length + additions.length
  if (combinedCount > maxImageCount.value) {
    error.value = `合同图片最多上传 ${maxImageCount.value} 张`
    return
  }
  const combinedSize =
    existing.reduce((sum, item) => sum + item.file.size, 0) +
    additions.reduce((sum, value) => sum + value.size, 0)
  if (combinedSize > maxBatchSizeMb.value * 1024 * 1024) {
    error.value = `合同图片总大小不得超过 ${maxBatchSizeMb.value} MB`
    return
  }

  if (!isImageBatch.value) clearSelection()
  selectedFiles.value = [...existing, ...additions.map(asSelected)]
  if (!meta.value.name && selectedFiles.value.length) {
    meta.value.name = selectedFiles.value[0].file.name.replace(/\.[^.]+$/, '')
  }
  contract.value = null
  task.value = null
}

function changed(event: Event) {
  const input = event.target as HTMLInputElement
  selectFiles(Array.from(input.files || []))
  input.value = ''
}

function dropped(event: DragEvent) {
  dragging.value = false
  if (!uploading.value) selectFiles(Array.from(event.dataTransfer?.files || []))
}

function openPicker() {
  if (!uploading.value) fileInput.value?.click()
}

function removeFile(index: number) {
  release(selectedFiles.value[index])
  selectedFiles.value.splice(index, 1)
  contract.value = null
  task.value = null
}

function moveFile(index: number, offset: number) {
  const target = index + offset
  if (target < 0 || target >= selectedFiles.value.length) return
  const next = [...selectedFiles.value]
  ;[next[index], next[target]] = [next[target], next[index]]
  selectedFiles.value = next
}

function sortByFilename() {
  selectedFiles.value = [...selectedFiles.value].sort((left, right) =>
    filenameCollator.compare(left.file.name, right.file.name),
  )
}

async function watchTask() {
  if (!contract.value || stopped) return
  try {
    const { data } = await api.get<{ task: ReviewTask }>(`/contracts/${contract.value.id}/review-status`)
    task.value = data.task
    if (data.task.status === 'SUCCESS') {
      await router.push(`/contracts/${contract.value.id}`)
      return
    }
    if (data.task.status === 'FAILED') return
    poll = setTimeout(watchTask, 1000)
  } catch (e) {
    error.value = errorMessage(e)
  }
}

async function start(demo?: string) {
  error.value = ''
  uploading.value = true
  uploadPercent.value = 0
  try {
    if (demo) {
      contract.value = (await api.post<Contract>(`/demo/contracts/${encodeURIComponent(demo)}/upload`)).data
    } else {
      if (!selectedFiles.value.length) return
      const data = new FormData()
      if (selectedFiles.value.length > 1) {
        selectedFiles.value.forEach((item) => data.append('files', item.file, item.file.name))
      } else {
        data.append('file', selectedFiles.value[0].file, selectedFiles.value[0].file.name)
      }
      data.append('name', meta.value.name)
      data.append('partner_name', meta.value.partner_name)
      data.append('amount', meta.value.amount)
      data.append('contract_type', meta.value.contract_type)
      data.append('business_context', meta.value.business_context)
      contract.value = (
        await api.post<Contract>('/contracts/upload', data, {
          onUploadProgress: (event) => {
            uploadPercent.value = Math.round((event.loaded / (event.total || 1)) * 100)
          },
        })
      ).data
    }
    task.value = (await api.post<ReviewTask>(`/contracts/${contract.value.id}/review`)).data
    await watchTask()
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    uploading.value = false
  }
}

onMounted(async () => {
  try {
    demos.value = (await api.get('/demo/contracts')).data
  } catch {
    /* Upload remains usable when fixtures are unavailable. */
  }
})

onBeforeUnmount(() => {
  stopped = true
  clearTimeout(poll)
  selectedFiles.value.forEach(release)
})
</script>

<template>
  <div class="upload-page">
    <div class="page-heading">
      <div>
        <span class="eyebrow">INTELLIGENT CONTRACT REVIEW</span>
        <h1>让合同风险，清晰可见</h1>
        <p>上传原始合同，获取有证据的风险分析与可执行的修改建议。</p>
      </div>
      <span class="tag-outline">
        {{ system.status?.llm.mock ? 'Mock 离线演示' : system.status?.llm.model || '当前模型待配置' }}
      </span>
    </div>
    <div class="upload-grid">
      <section class="panel upload-panel">
        <div class="section-heading">
          <h3>上传合同</h3>
          <span class="muted">01 / 创建审核</span>
        </div>
        <div
          v-if="!task"
          class="dropzone"
          :class="{ dragging, selected: selectedFiles.length > 0 }"
          @dragover.prevent="dragging = true"
          @dragleave.prevent="dragging = false"
          @drop.prevent="dropped"
        >
          <input
            id="contract-upload"
            ref="fileInput"
            class="upload-input"
            type="file"
            accept=".docx,.pdf,.png,.jpg,.jpeg"
            aria-label="选择一份合同文件或多张合同图片"
            :disabled="uploading"
            multiple
            @change="changed"
          />
          <button v-if="!selectedFiles.length" type="button" class="upload-picker" @click="openPicker">
            <span class="upload-icon"><UploadCloud :size="34" /></span>
            <h3>拖拽合同到这里，或点击上传</h3>
            <p>一份 Word / PDF，或同时选择多张 PNG / JPG 合同图片</p>
            <small>
              单文件不超过 {{ maxFileSizeMb }} MB · 多图最多 {{ maxImageCount }} 张 / 共
              {{ maxBatchSizeMb }} MB
            </small>
          </button>
          <div v-else class="selected-upload">
            <div class="selected-upload-heading">
              <div>
                <span class="upload-icon upload-icon-small">
                  <Images v-if="isImageBatch" :size="24" />
                  <FileText v-else :size="24" />
                </span>
                <div aria-live="polite">
                  <h3>{{ isImageBatch ? `已选择 ${selectedFiles.length} 张合同图片` : '已选择合同文件' }}</h3>
                  <p v-if="isImageBatch">
                    将按下方顺序合并为 {{ selectedFiles.length }} 页 PDF，提交前请核对页码。
                  </p>
                  <p v-else>{{ sizeLabel(totalSize) }} · 已准备就绪</p>
                </div>
              </div>
              <div class="selected-upload-tools">
                <el-button v-if="selectedFiles.length > 1" @click="sortByFilename">
                  <ListOrdered :size="16" />
                  按文件名排序
                </el-button>
                <el-button @click="openPicker">
                  <Plus :size="16" />
                  {{ isImageBatch ? '继续添加图片' : '重新选择' }}
                </el-button>
                <el-button @click="clearSelection">清空</el-button>
              </div>
            </div>
            <p v-if="selectedFiles.length > 1" class="page-order-note">
              已使用自然排序（如第 2 页排在第 10 页前）；最终页序以此列表为准，可用箭头调整。
            </p>
            <ol class="page-order-list" aria-label="合同图片页序">
              <li
                v-for="(item, index) in selectedFiles"
                :key="item.id"
                class="page-order-item"
                data-testid="page-order-item"
              >
                <span class="page-number">{{ isImageBatch ? `第 ${index + 1} 页` : '合同文件' }}</span>
                <img v-if="item.previewUrl" :src="item.previewUrl" alt="" class="page-thumbnail" />
                <span v-else class="page-thumbnail file-thumbnail"><FileText :size="22" /></span>
                <span class="page-file-meta">
                  <strong>{{ item.file.name }}</strong>
                  <small>{{ sizeLabel(item.file.size) }}</small>
                </span>
                <span class="page-order-actions">
                  <button
                    v-if="isImageBatch && selectedFiles.length > 1"
                    type="button"
                    class="order-button"
                    :disabled="index === 0"
                    :aria-label="`将 ${item.file.name} 上移`"
                    title="上移一页"
                    @click="moveFile(index, -1)"
                  >
                    <ArrowUp :size="18" />
                  </button>
                  <button
                    v-if="isImageBatch && selectedFiles.length > 1"
                    type="button"
                    class="order-button"
                    :disabled="index === selectedFiles.length - 1"
                    :aria-label="`将 ${item.file.name} 下移`"
                    title="下移一页"
                    @click="moveFile(index, 1)"
                  >
                    <ArrowDown :size="18" />
                  </button>
                  <button
                    type="button"
                    class="order-button remove-order-button"
                    :aria-label="`移除 ${item.file.name}`"
                    title="移除"
                    @click="removeFile(index)"
                  >
                    <X :size="18" />
                  </button>
                </span>
              </li>
            </ol>
            <div v-if="isImageBatch" class="batch-summary">
              <span>{{ selectedFiles.length }} / {{ maxImageCount }} 张</span>
              <span>{{ sizeLabel(totalSize) }} / {{ maxBatchSizeMb }} MB</span>
            </div>
          </div>
        </div>
        <div v-if="!task && selectedFiles.length" class="contract-meta">
          <div class="section-heading">
            <h3>合同基本信息</h3>
            <span class="muted">02 / 业务登记</span>
          </div>
          <div class="form-grid">
            <el-input v-model="meta.name" placeholder="合同名称" aria-label="合同名称" maxlength="120" />
            <el-input
              v-model="meta.partner_name"
              placeholder="对方单位"
              aria-label="对方单位"
              maxlength="120"
            />
            <el-input
              v-model="meta.amount"
              placeholder="合同金额（如 500000 元）"
              aria-label="合同金额"
              maxlength="60"
            />
            <el-select v-model="meta.contract_type" aria-label="合同类型">
              <el-option
                v-for="option in typeOptions"
                :key="option[0]"
                :label="option[1]"
                :value="option[0]"
              />
            </el-select>
          </div>
          <el-input
            v-model="meta.business_context"
            type="textarea"
            :rows="2"
            maxlength="1000"
            aria-label="业务背景"
            placeholder="业务背景与需要法务重点关注的事项（可选）"
          />
          <p class="muted upload-meta-note">
            提交后系统自动执行 AI 预审，完成后进入全公司共享法务审核池。
          </p>
        </div>
        <el-alert v-if="error" :title="error" type="error" show-icon :closable="false" class="upload-error" />        <el-progress v-if="uploading && !task" :percentage="uploadPercent" />
        <ReviewProgress v-if="task" :task="task" />
        <div class="upload-actions">
          <div>
            <ShieldCheck :size="17" />
            <span>
              {{
                isImageBatch && selectedFiles.length > 1
                  ? '多图按确认顺序合并 · 安全存储'
                  : '文件安全存储 · 保留原始合同'
              }}
            </span>
          </div>
          <el-button
            v-if="!task"
            type="primary"
            size="large"
            :disabled="!selectedFiles.length"
            :loading="uploading"
            @click="start()"
          >
            开始智能审核
            <ArrowRight :size="17" />
          </el-button>
          <el-button
            v-else-if="contract"
            type="primary"
            size="large"
            @click="router.push(`/contracts/${contract.id}`)"
          >
            查看{{ task.status === 'FAILED' ? '已保存结果' : '审核进度' }}
            <ArrowRight :size="17" />
          </el-button>
        </div>
        <div v-if="task?.status === 'RUNNING'" class="surface-note">
          <LoaderCircle :size="16" class="spin" />
          审核在后台持续进行，可以离开此页面。实际进度由服务端同步。
        </div>
      </section>
      <aside class="upload-aside">
        <section class="panel">
          <div class="section-heading"><h3>一次审核，完整洞察</h3></div>
          <div class="feature-step">
            <span>01</span>
            <div>
              <h4>解析文档与扫描件</h4>
              <p>保留段落、表格、页码与 OCR 位置。</p>
            </div>
          </div>
          <div class="feature-step">
            <span>02</span>
            <div>
              <h4>识别风险并关联证据</h4>
              <p>企业规则与模型结合，展示分级及原文。</p>
            </div>
          </div>
          <div class="feature-step">
            <span>03</span>
            <div>
              <h4>比较标准与生成建议</h4>
              <p>补充缺失条款，保留修改前后对比。</p>
            </div>
          </div>
          <div class="feature-step">
            <span>04</span>
            <div>
              <h4>复核、问答与导出</h4>
              <p>记录人工反馈，导出 HTML / PDF 报告。</p>
            </div>
          </div>
        </section>
        <div class="scan-tip">
          <ScanLine :size="25" />
          <h4>扫描件也能审核</h4>
          <p>真实 OCR + 印章候选 + 签署区域检查。无法可靠判断的区域标为“需人工复核”。</p>
        </div>
      </aside>
    </div>
    <section v-if="demos.length" class="demo-section">
      <div class="section-heading">
        <div>
          <h3>先体验一份示例合同</h3>
          <p>全部为合成演示数据，不代表真实企业交易或模型准确率。</p>
        </div>
        <span class="tag-outline">SYNTHETIC DEMO</span>
      </div>
      <div class="demo-grid">
        <button
          v-for="demo in demos.slice(0, 6)"
          :key="demo.filename"
          class="demo-item"
          :disabled="uploading || !!task"
          @click="start(demo.filename)"
        >
          <ScanLine v-if="demo.kind === 'scan'" :size="23" />
          <FileText v-else :size="23" />
          <div>
            <strong>{{ demo.label }}</strong>
            <small>
              {{ demo.kind === 'scan' ? 'OCR / 印章 / 签名候选' : '类型 / 要素 / 风险 / 标准条款' }}
            </small>
          </div>
          <Sparkles :size="15" />
        </button>
      </div>
    </section>
  </div>
</template>

<style scoped>
.contract-meta {
  margin: 12px 0 4px;
  display: grid;
  gap: 10px;
}
.contract-meta .form-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}
.upload-meta-note {
  margin: 0;
  font-size: 0.78rem;
}
@media (max-width: 720px) {
  .contract-meta .form-grid {
    grid-template-columns: 1fr;
  }
}
</style>

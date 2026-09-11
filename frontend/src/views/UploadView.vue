<script setup lang="ts">
import { onMounted, onBeforeUnmount, ref } from 'vue'
import { useRouter } from 'vue-router'
import {
  UploadCloud,
  FileText,
  X,
  ArrowRight,
  ScanLine,
  ShieldCheck,
  Sparkles,
  LoaderCircle,
} from 'lucide-vue-next'
import { api, errorMessage } from '../api/client'
import { useSystemStore } from '../stores/system'
import { sizeLabel } from '../utils/format'
import type { Contract, ReviewTask } from '../types'
import ReviewProgress from '../components/ReviewProgress.vue'
const router = useRouter(),
  system = useSystemStore(),
  file = ref<File | null>(null),
  dragging = ref(false),
  uploading = ref(false),
  uploadPercent = ref(0),
  error = ref(''),
  contract = ref<Contract | null>(null),
  task = ref<ReviewTask | null>(null)
const demos = ref<{ filename: string; label: string; kind: string }[]>([])
let poll: ReturnType<typeof setTimeout> | undefined,
  stopped = false
function selectFile(value: File | undefined) {
  error.value = ''
  if (!value) return
  const ext = value.name.split('.').pop()?.toLowerCase()
  if (!['pdf', 'docx', 'png', 'jpg', 'jpeg'].includes(ext || '')) {
    error.value = '请选择 PDF、DOCX、PNG 或 JPG 文件'
    return
  }
  const limit = system.status?.settings.max_upload_size_mb || 30
  if (value.size > limit * 1024 * 1024) {
    error.value = `文件大小不得超过 ${limit} MB`
    return
  }
  file.value = value
  contract.value = null
  task.value = null
}
function changed(event: Event) {
  selectFile((event.target as HTMLInputElement).files?.[0])
}
function dropped(event: DragEvent) {
  dragging.value = false
  selectFile(event.dataTransfer?.files[0])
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
      if (!file.value) return
      const data = new FormData()
      data.append('file', file.value)
      contract.value = (
        await api.post<Contract>('/contracts/upload', data, {
          onUploadProgress: (e) => {
            uploadPercent.value = Math.round((e.loaded / (e.total || 1)) * 100)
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
          :class="{ dragging, selected: !!file }"
          @dragover.prevent="dragging = true"
          @dragleave.prevent="dragging = false"
          @drop.prevent="dropped"
        >
          <input
            id="contract-upload"
            type="file"
            accept=".docx,.pdf,.png,.jpg,.jpeg"
            aria-label="选择合同文件"
            :disabled="uploading"
            @change="changed"
          />
          <template v-if="!file">
            <span class="upload-icon"><UploadCloud :size="34" /></span>
            <h3>拖拽合同到这里，或点击上传</h3>
            <p>支持 Word、PDF、PNG、JPG 格式</p>
            <small>
              单个文件不超过 {{ system.status?.settings.max_upload_size_mb || 30 }} MB ·
              自动识别电子版与扫描件
            </small>
          </template>
          <template v-else>
            <span class="upload-icon"><FileText :size="34" /></span>
            <h3>{{ file.name }}</h3>
            <p>{{ sizeLabel(file.size) }} · 已准备就绪</p>
            <el-button text @click.stop="file = null" class="remove-file">
              <X :size="14" />
              重新选择
            </el-button>
          </template>
        </div>
        <el-alert v-if="error" :title="error" type="error" show-icon :closable="false" class="upload-error" />
        <el-progress v-if="uploading && !task" :percentage="uploadPercent" />
        <ReviewProgress v-if="task" :task="task" />
        <div class="upload-actions">
          <div>
            <ShieldCheck :size="17" />
            <span>文件安全存储 · 保留原始合同</span>
          </div>
          <el-button
            v-if="!task"
            type="primary"
            size="large"
            :disabled="!file"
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

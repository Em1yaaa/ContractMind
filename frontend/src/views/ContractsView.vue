<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { ElMessage, ElMessageBox, type UploadFile } from 'element-plus'
import {
  deleteContract, getContract, getChunks, getParsedContent, getParseStatus,
  listContracts, openContractDownload, parseContract, uploadContract,
  type ChunkPage, type ContractRecord, type ParsedContent, type ParseStatus,
} from '../services/contracts'

const records = ref<ContractRecord[]>([])
const total = ref(0), page = ref(1), size = ref(10), loading = ref(false)
const uploadVisible = ref(false), detailVisible = ref(false)
const selectedFile = ref<File>(), contractName = ref(''), progress = ref(0), uploading = ref(false)
const detail = ref<ContractRecord>(), parseStatus = ref<ParseStatus>(), parsed = ref<ParsedContent>()
const chunkData = ref<ChunkPage>(), textMode = ref<'clean' | 'raw'>('clean'), chunkPage = ref(1)
let pollTimer: number | undefined
let pollFailures = 0
const parsing = computed(() => ['PENDING', 'PARSING'].includes(parseStatus.value?.task?.status || ''))

async function load() {
  loading.value = true
  try { const data = await listContracts(page.value, size.value); records.value = data.records; total.value = data.total }
  finally { loading.value = false }
}
function choose(file: UploadFile) {
  const raw = file.raw
  if (!raw) return
  if (raw.size > 50 * 1024 * 1024) { ElMessage.error('文件不能超过 50 MB'); return }
  selectedFile.value = raw
}
async function submit() {
  if (!selectedFile.value) { ElMessage.warning('请先选择文件'); return }
  uploading.value = true
  try {
    await uploadContract(selectedFile.value, contractName.value, value => progress.value = value)
    ElMessage.success('上传成功'); uploadVisible.value = false; selectedFile.value = undefined
    contractName.value = ''; progress.value = 0; page.value = 1; await load()
  } catch (error: any) { ElMessage.error(error.response?.data?.message || '上传失败') }
  finally { uploading.value = false }
}
async function showDetail(id: number) {
  detail.value = await getContract(id); detailVisible.value = true
  await refreshParsing(id)
  if (parsing.value) startPolling()
}
async function refreshParsing(id: number) {
  parseStatus.value = await getParseStatus(id)
  if (parseStatus.value.task?.status === 'SUCCESS') {
    parsed.value = await getParsedContent(id)
    chunkData.value = await getChunks(id, chunkPage.value, 10)
  }
}
async function startParsing() {
  if (!detail.value || parsing.value) return
  try {
    const reparse = ['PARSED', 'PARSE_FAILED'].includes(parseStatus.value?.contractStatus || '')
    const accepted = await parseContract(detail.value.id, reparse)
    parseStatus.value = { contractId: accepted.contractId, contractStatus: 'PARSING', task: {
      id: accepted.taskId, status: accepted.status, parserType: detail.value.document.fileExtension.toUpperCase(),
      attemptCount: 0, maxAttempts: 3, messageId: accepted.messageId, workerId: null,
      startedAt: null, heartbeatAt: null, nextRetryAt: null, finishedAt: null, errorCode: null, errorMessage: null,
    } }
    ElMessage.success('解析任务已进入队列'); startPolling()
  } catch (error: any) { ElMessage.error(error.response?.data?.message || '解析任务提交失败') }
}
function startPolling() {
  stopPolling(); pollFailures = 0
  pollTimer = window.setInterval(async () => {
    if (!detail.value || !detailVisible.value) return stopPolling()
    try {
      await refreshParsing(detail.value.id); pollFailures = 0
      if (!parsing.value) { stopPolling(); await load() }
    } catch {
      pollFailures++
      if (pollFailures >= 3) { stopPolling(); ElMessage.warning('状态查询连续失败，轮询已暂停，请稍后重新打开详情') }
    }
  }, 2000)
}
function stopPolling() { if (pollTimer !== undefined) { window.clearInterval(pollTimer); pollTimer = undefined } }
async function changeChunkPage(value: number) { if (detail.value) { chunkPage.value = value; chunkData.value = await getChunks(detail.value.id, value, 10) } }
function previewText() { const value = textMode.value === 'clean' ? parsed.value?.cleanText : parsed.value?.rawText; return value && value.length > 20000 ? `${value.slice(0, 20000)}\n\n……预览已截断，请通过 chunk 分页继续查看。` : value }
async function remove(row: ContractRecord) { await ElMessageBox.confirm(`确认删除“${row.contractName}”及其原始文件吗？`, '删除确认', { type: 'warning' }); await deleteContract(row.id); ElMessage.success('已删除'); await load() }
function formatSize(value: number) { return value < 1024 * 1024 ? `${(value / 1024).toFixed(1)} KB` : `${(value / 1024 / 1024).toFixed(1)} MB` }

watch(detailVisible, visible => { if (!visible) stopPolling() })
onMounted(load)
onBeforeUnmount(stopPolling)
</script>

<template>
  <div class="app-shell">
    <header class="app-header"><div><span class="logo-mark">CM</span><strong>合同管理</strong></div><el-button @click="$router.push('/dashboard')">返回首页</el-button></header>
    <main class="contracts-content">
      <div class="page-heading"><div><h1>合同列表</h1><p class="muted">解析任务通过 RabbitMQ 异步执行，详情页每两秒刷新状态。</p></div><el-button type="primary" @click="uploadVisible = true">上传合同</el-button></div>
      <el-table v-loading="loading" :data="records"><el-table-column prop="id" label="ID" width="80"/><el-table-column prop="contractName" label="合同名称" min-width="180"/><el-table-column prop="document.originalFilename" label="原文件名" min-width="190"/><el-table-column prop="status" label="状态" width="120"/><el-table-column label="大小" width="110"><template #default="{ row }">{{ formatSize(row.document.fileSize) }}</template></el-table-column><el-table-column prop="createdAt" label="上传时间" width="180"/><el-table-column label="操作" width="230" fixed="right"><template #default="{ row }"><el-button link type="primary" @click="showDetail(row.id)">详情</el-button><el-button link type="primary" @click="openContractDownload(row.id)">下载</el-button><el-button link type="danger" @click="remove(row)">删除</el-button></template></el-table-column></el-table>
      <el-pagination v-model:current-page="page" v-model:page-size="size" :total="total" layout="total, sizes, prev, pager, next" @change="load"/>
    </main>
    <el-dialog v-model="uploadVisible" title="上传合同" width="520"><el-form label-position="top"><el-form-item label="合同名称（可选）"><el-input v-model="contractName" maxlength="255" show-word-limit/></el-form-item><el-form-item label="合同文件"><el-upload :auto-upload="false" :limit="1" accept=".pdf,.docx,.jpg,.jpeg,.png" :on-change="choose"><el-button>选择文件</el-button><template #tip><div class="el-upload__tip">PDF/DOCX/JPG/JPEG/PNG，最大 50 MB</div></template></el-upload></el-form-item><el-progress v-if="uploading" :percentage="progress"/></el-form><template #footer><el-button @click="uploadVisible = false">取消</el-button><el-button type="primary" :loading="uploading" @click="submit">上传</el-button></template></el-dialog>
    <el-dialog v-model="detailVisible" title="合同详情与解析" width="860">
      <el-descriptions v-if="detail" :column="2" border><el-descriptions-item label="合同名称">{{ detail.contractName }}</el-descriptions-item><el-descriptions-item label="合同状态">{{ parseStatus?.contractStatus || detail.status }}</el-descriptions-item><el-descriptions-item label="任务状态">{{ parseStatus?.task?.status || '-' }}</el-descriptions-item><el-descriptions-item label="解析器">{{ parseStatus?.task?.parserType || '-' }}</el-descriptions-item><el-descriptions-item label="当前尝试">{{ parseStatus?.task ? `${parseStatus.task.attemptCount}/${parseStatus.task.maxAttempts}` : '-' }}</el-descriptions-item><el-descriptions-item label="下次重试">{{ parseStatus?.task?.nextRetryAt || '-' }}</el-descriptions-item><el-descriptions-item label="心跳时间">{{ parseStatus?.task?.heartbeatAt || '-' }}</el-descriptions-item><el-descriptions-item label="完成时间">{{ parseStatus?.task?.finishedAt || '-' }}</el-descriptions-item></el-descriptions>
      <el-alert v-if="parseStatus?.task?.status === 'FAILED'" :title="`${parseStatus.task.errorCode}: ${parseStatus.task.errorMessage}`" type="error" :closable="false" style="margin-top:16px"/>
      <div style="margin:16px 0"><el-button type="primary" :loading="parsing" :disabled="parsing" @click="startParsing">{{ ['PARSED','PARSE_FAILED'].includes(parseStatus?.contractStatus || '') ? '重新解析' : '开始解析' }}</el-button></div>
      <template v-if="parsed"><el-descriptions :column="2" border><el-descriptions-item label="字符数">{{ parsed.characterCount }}</el-descriptions-item><el-descriptions-item label="段落数">{{ parsed.paragraphCount }}</el-descriptions-item></el-descriptions><el-radio-group v-model="textMode" style="margin:16px 0"><el-radio-button value="clean">清洗文本</el-radio-button><el-radio-button value="raw">原始文本</el-radio-button></el-radio-group><el-input :model-value="previewText()" type="textarea" readonly :rows="12"/><h3>文本分段</h3><el-collapse><el-collapse-item v-for="chunk in chunkData?.records" :key="chunk.chunkIndex" :title="`Chunk ${chunk.chunkIndex} · ${chunk.characterCount} 字符`"><pre class="chunk-text">{{ chunk.chunkText }}</pre></el-collapse-item></el-collapse><el-pagination v-if="chunkData" :current-page="chunkPage" :page-size="10" :total="chunkData.total" layout="total, prev, pager, next" @current-change="changeChunkPage"/></template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox, type UploadFile } from 'element-plus'
import { deleteContract, getContract, listContracts, openContractDownload, uploadContract, type ContractRecord } from '../services/contracts'

const records = ref<ContractRecord[]>([]), total = ref(0), page = ref(1), size = ref(10), loading = ref(false)
const uploadVisible = ref(false), detailVisible = ref(false), selectedFile = ref<File>(), contractName = ref(''), progress = ref(0), uploading = ref(false), detail = ref<ContractRecord>()
async function load() { loading.value = true; try { const data = await listContracts(page.value, size.value); records.value = data.records; total.value = data.total } finally { loading.value = false } }
function choose(file: UploadFile) { const raw = file.raw; if (!raw) return; if (raw.size > 50 * 1024 * 1024) { ElMessage.error('文件不能超过 50 MB'); return } selectedFile.value = raw }
async function submit() { if (!selectedFile.value) { ElMessage.warning('请先选择文件'); return } uploading.value = true; try { await uploadContract(selectedFile.value, contractName.value, v => progress.value = v); ElMessage.success('上传成功'); uploadVisible.value = false; selectedFile.value = undefined; contractName.value = ''; progress.value = 0; page.value = 1; await load() } catch (e: any) { ElMessage.error(e.response?.data?.message || '上传失败') } finally { uploading.value = false } }
async function showDetail(id: number) { detail.value = await getContract(id); detailVisible.value = true }
async function remove(row: ContractRecord) { await ElMessageBox.confirm(`确认删除“${row.contractName}”及其原始文件吗？`, '删除确认', { type: 'warning' }); await deleteContract(row.id); ElMessage.success('已删除'); await load() }
function formatSize(value: number) { return value < 1024 * 1024 ? `${(value / 1024).toFixed(1)} KB` : `${(value / 1024 / 1024).toFixed(1)} MB` }
onMounted(load)
</script>

<template>
  <div class="app-shell"><header class="app-header"><div><span class="logo-mark">CM</span><strong>合同管理</strong></div><el-button @click="$router.push('/dashboard')">返回首页</el-button></header>
    <main class="contracts-content"><div class="page-heading"><div><h1>合同列表</h1><p class="muted">普通用户仅能看到自己的合同，ADMIN 可查看全部。</p></div><el-button type="primary" @click="uploadVisible = true">上传合同</el-button></div>
      <el-table v-loading="loading" :data="records"><el-table-column prop="id" label="ID" width="80"/><el-table-column prop="contractName" label="合同名称" min-width="180"/><el-table-column prop="document.originalFilename" label="原文件名" min-width="190"/><el-table-column prop="status" label="状态" width="120"/><el-table-column label="大小" width="110"><template #default="{ row }">{{ formatSize(row.document.fileSize) }}</template></el-table-column><el-table-column prop="createdAt" label="上传时间" width="180"/><el-table-column label="操作" width="230" fixed="right"><template #default="{ row }"><el-button link type="primary" @click="showDetail(row.id)">详情</el-button><el-button link type="primary" @click="openContractDownload(row.id)">下载</el-button><el-button link type="danger" @click="remove(row)">删除</el-button></template></el-table-column></el-table>
      <el-pagination v-model:current-page="page" v-model:page-size="size" :total="total" layout="total, sizes, prev, pager, next" @change="load"/>
    </main>
    <el-dialog v-model="uploadVisible" title="上传合同" width="520"><el-form label-position="top"><el-form-item label="合同名称（可选）"><el-input v-model="contractName" maxlength="255" show-word-limit/></el-form-item><el-form-item label="合同文件"><el-upload :auto-upload="false" :limit="1" accept=".pdf,.docx,.jpg,.jpeg,.png" :on-change="choose"><el-button>选择文件</el-button><template #tip><div class="el-upload__tip">PDF/DOCX/JPG/JPEG/PNG，最大 50 MB</div></template></el-upload></el-form-item><el-progress v-if="uploading" :percentage="progress"/></el-form><template #footer><el-button @click="uploadVisible = false">取消</el-button><el-button type="primary" :loading="uploading" @click="submit">上传</el-button></template></el-dialog>
    <el-dialog v-model="detailVisible" title="合同详情" width="580"><el-descriptions v-if="detail" :column="1" border><el-descriptions-item label="合同名称">{{ detail.contractName }}</el-descriptions-item><el-descriptions-item label="所有者 ID">{{ detail.ownerUserId }}</el-descriptions-item><el-descriptions-item label="状态">{{ detail.status }}</el-descriptions-item><el-descriptions-item label="原文件名">{{ detail.document.originalFilename }}</el-descriptions-item><el-descriptions-item label="Content-Type">{{ detail.document.contentType }}</el-descriptions-item><el-descriptions-item label="SHA-256">{{ detail.document.sha256 }}</el-descriptions-item></el-descriptions></el-dialog>
  </div>
</template>

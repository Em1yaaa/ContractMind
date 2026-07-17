<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { listAdminParseTasks, retryAdminParseTask, type ParseTaskRecord } from '../services/contracts'

const records = ref<ParseTaskRecord[]>([]), total = ref(0), page = ref(1), size = ref(20)
const status = ref(''), loading = ref(false)
async function load() { loading.value = true; try { const data = await listAdminParseTasks(page.value, size.value, status.value); records.value = data.records; total.value = data.total } finally { loading.value = false } }
async function retry(task: ParseTaskRecord) { await retryAdminParseTask(task.id); ElMessage.success('已创建新的解析任务'); await load() }
onMounted(load)
</script>

<template><div class="app-shell"><header class="app-header"><strong>解析任务管理</strong><el-button @click="$router.push('/dashboard')">返回首页</el-button></header><main class="contracts-content"><div class="page-heading"><h1>RabbitMQ 解析任务</h1><div><el-select v-model="status" clearable placeholder="状态" style="width:150px" @change="load"><el-option v-for="value in ['PENDING','PARSING','SUCCESS','FAILED']" :key="value" :value="value"/></el-select></div></div><el-table v-loading="loading" :data="records"><el-table-column prop="id" label="任务 ID" width="90"/><el-table-column prop="contractId" label="合同 ID" width="90"/><el-table-column prop="status" label="状态"/><el-table-column prop="parserType" label="解析器"/><el-table-column label="Attempt"><template #default="{row}">{{ row.attemptCount }}/{{ row.maxAttempts || 3 }}</template></el-table-column><el-table-column prop="workerId" label="Worker"/><el-table-column prop="createdAt" label="创建时间" width="180"/><el-table-column prop="errorCode" label="错误码"/><el-table-column label="操作" width="100"><template #default="{row}"><el-button v-if="row.status === 'FAILED'" link type="primary" @click="retry(row)">重试</el-button></template></el-table-column></el-table><el-pagination v-model:current-page="page" :page-size="size" :total="total" layout="total, prev, pager, next" @current-change="load"/></main></div></template>

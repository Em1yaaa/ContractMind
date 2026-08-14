<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { useRouter } from 'vue-router'
import { listAdminAuditTasks, retryAdminAuditTask, type AdminAuditTask } from '../services/contracts'

const router = useRouter()
const rows = ref<AdminAuditTask[]>([])
const total = ref(0)
const page = ref(1)
const size = ref(20)
const status = ref('')
const loading = ref(false)

async function load() {
  loading.value = true
  try {
    const data = await listAdminAuditTasks(page.value, size.value, status.value)
    rows.value = data.records
    total.value = data.total
  } finally {
    loading.value = false
  }
}

async function retry(id: number) {
  try {
    await retryAdminAuditTask(id)
    ElMessage.success('已创建新的审核任务，原失败记录保持不变')
    await load()
  } catch (error: any) {
    ElMessage.error(error.response?.data?.message || '任务重试失败')
  }
}

onMounted(load)
</script>

<template>
  <div class="app-shell">
    <header class="app-header">
      <div><span class="logo-mark">CM</span><strong>统一审核任务</strong></div>
      <el-button @click="router.push('/dashboard')">返回首页</el-button>
    </header>
    <main class="contracts-content">
      <div class="page-heading">
        <div><p class="eyebrow">ADMIN · CONTRACT.AUDIT.*</p><h1>审核任务管理</h1><p class="muted">查看阶段、消费者、尝试次数和明确错误码；重试不会修改原失败记录。</p></div>
        <el-select v-model="status" clearable placeholder="全部状态" @change="load">
          <el-option v-for="value in ['PENDING','RUNNING','RETRY_WAIT','SUCCESS','FAILED']" :key="value" :label="value" :value="value" />
        </el-select>
      </div>
      <el-table v-loading="loading" :data="rows">
        <el-table-column prop="id" label="任务 ID" width="90" />
        <el-table-column prop="contractId" label="合同 ID" width="100" />
        <el-table-column prop="status" label="状态" width="110" />
        <el-table-column prop="currentStage" label="当前阶段" width="130" />
        <el-table-column prop="attemptCount" label="尝试次数" width="90" />
        <el-table-column prop="workerId" label="Worker" />
        <el-table-column prop="errorCode" label="错误码" />
        <el-table-column prop="createdAt" label="创建时间" width="180" />
        <el-table-column label="操作" width="90">
          <template #default="{ row }"><el-button v-if="row.status === 'FAILED'" link type="primary" @click="retry(row.id)">重试</el-button></template>
        </el-table-column>
      </el-table>
      <el-pagination v-model:current-page="page" v-model:page-size="size" :total="total" layout="total, sizes, prev, pager, next" @change="load" />
    </main>
  </div>
</template>

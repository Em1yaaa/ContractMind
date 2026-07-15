<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { getBackendHealth } from './services/health'

const backendStatus = ref<'checking' | 'up' | 'down'>('checking')

onMounted(async () => {
  try {
    const result = await getBackendHealth()
    backendStatus.value = result.status === 'UP' ? 'up' : 'down'
  } catch {
    backendStatus.value = 'down'
  }
})
</script>

<template>
  <main class="welcome-page">
    <section class="welcome-card">
      <p class="eyebrow">CONTRACTMIND</p>
      <h1>企业合同智能审核与风险预警系统</h1>
      <p class="description">
        第一阶段应用骨架已启动。下一步将实现用户登录、合同上传和文档解析。
      </p>
      <el-alert
        :title="backendStatus === 'up' ? '后端连接正常' : backendStatus === 'down' ? '后端尚未连接' : '正在检查后端连接'"
        :type="backendStatus === 'up' ? 'success' : backendStatus === 'down' ? 'warning' : 'info'"
        :closable="false"
        show-icon
      />
    </section>
  </main>
</template>


<script setup lang="ts">
import { useRouter } from 'vue-router'
import { useAuthStore } from '../stores/auth'
const auth = useAuthStore(); const router = useRouter()
async function logout() { auth.signOut(); await router.replace('/login') }
</script>

<template><div class="app-shell"><header class="app-header"><div><span class="logo-mark">CM</span><strong>ContractMind</strong></div><div class="user-actions"><el-tag effect="plain">{{ auth.user?.roleCode }}</el-tag><span>{{ auth.user?.displayName || auth.user?.username }}</span><el-button plain @click="logout">退出登录</el-button></div></header><main class="dashboard-content"><p class="eyebrow">PHASE 5</p><h1>合同异步解析</h1><p class="description">合同解析任务已通过 RabbitMQ 可靠投递，并支持重试、死信和卡死恢复。</p><div class="milestone-grid"><el-card shadow="never"><template #header>当前用户</template><p>用户名：{{ auth.user?.username }}</p><p>显示名称：{{ auth.user?.displayName }}</p><p>角色：{{ auth.user?.roleCode }}</p></el-card><el-card shadow="never"><template #header>合同管理</template><p>上传 PDF、DOCX 或图片，并查看异步解析进度。</p><el-button type="primary" @click="router.push('/contracts')">进入合同管理</el-button></el-card><el-card v-if="auth.user?.roleCode === 'ADMIN'" shadow="never"><template #header>解析任务管理</template><p>查看失败、重试和 Worker 状态。</p><el-button @click="router.push('/admin/parse-tasks')">进入任务管理</el-button></el-card></div></main></div></template>

<script setup lang="ts">
import { useRouter } from 'vue-router'
import { useAuthStore } from '../stores/auth'

const auth = useAuthStore()
const router = useRouter()

async function logout() {
  auth.signOut()
  await router.replace('/login')
}
</script>

<template>
  <div class="app-shell">
    <header class="app-header">
      <div>
        <span class="logo-mark">CM</span>
        <strong>ContractMind</strong>
      </div>
      <div class="user-actions">
        <el-tag size="small" effect="plain">{{ auth.user?.roleCode }}</el-tag>
        <span>{{ auth.user?.displayName || auth.user?.username }}</span>
        <el-button plain @click="logout">退出登录</el-button>
      </div>
    </header>
    <main class="dashboard-content">
      <p class="eyebrow">DEVELOPMENT MILESTONE</p>
      <h1>登录鉴权链路已打通</h1>
      <p class="description">
        当前页面受 JWT 保护。下一阶段将实现合同上传、文件校验和 MinIO 对象存储。
      </p>
      <div class="milestone-grid">
        <el-card shadow="never">
          <template #header>当前用户</template>
          <p>用户名：{{ auth.user?.username }}</p>
          <p>显示名称：{{ auth.user?.displayName }}</p>
          <p>角色编码：{{ auth.user?.roleCode }}</p>
        </el-card>
        <el-card shadow="never">
          <template #header>鉴权方式</template>
          <p>Spring Security + JWT</p>
          <p>Token 保存在当前浏览器标签页的 sessionStorage。</p>
        </el-card>
        <el-card v-if="auth.user?.roleCode === 'ADMIN'" shadow="never">
          <template #header>管理员功能</template>
          <p>此区域仅对 ADMIN 显示。</p>
          <p>真正的访问控制由后端 `/api/admin/**` 权限规则执行。</p>
        </el-card>
      </div>
    </main>
  </div>
</template>

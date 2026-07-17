<script setup lang="ts">
import { useRouter } from 'vue-router'
import { useAuthStore } from '../stores/auth'
const auth = useAuthStore(); const router = useRouter()
async function logout() { auth.signOut(); await router.replace('/login') }
</script>

<template>
  <div class="app-shell">
    <header class="app-header">
      <div><span class="logo-mark">CM</span><strong>ContractMind</strong></div>
      <div class="user-actions"><el-tag effect="plain">{{ auth.user?.roleCode }}</el-tag><span>{{ auth.user?.displayName || auth.user?.username }}</span><el-button plain @click="logout">退出登录</el-button></div>
    </header>
    <main class="dashboard-content">
      <p class="eyebrow">PHASE 3</p><h1>合同文件管理</h1>
      <p class="description">上传后的原始文件存入私有 MinIO Bucket，数据库只保存合同与文件元数据。</p>
      <div class="milestone-grid">
        <el-card shadow="never"><template #header>当前用户</template><p>用户名：{{ auth.user?.username }}</p><p>显示名称：{{ auth.user?.displayName }}</p><p>角色：{{ auth.user?.roleCode }}</p></el-card>
        <el-card shadow="never"><template #header>合同管理</template><p>支持 PDF、DOCX、JPG、JPEG、PNG，单文件不超过 50 MB。</p><el-button type="primary" @click="router.push('/contracts')">进入合同管理</el-button></el-card>
      </div>
    </main>
  </div>
</template>

<script setup lang="ts">
import { reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ShieldCheck, ArrowRight, FileSearch, ScanLine, Scale, LockKeyhole } from 'lucide-vue-next'
import type { FormInstance } from 'element-plus'
import { useAuthStore } from '../stores/auth'
import { errorMessage } from '../api/client'
const auth = useAuthStore(),
  router = useRouter(),
  route = useRoute()
const form = reactive({ username: '', password: '' }),
  formRef = ref<FormInstance>(),
  loading = ref(false),
  error = ref('')
const rules = {
  username: [{ required: true, message: '请输入用户名', trigger: 'blur' }],
  password: [{ required: true, message: '请输入密码', trigger: 'blur' }],
}
async function submit() {
  if (!(await formRef.value?.validate().catch(() => false))) return
  loading.value = true
  error.value = ''
  try {
    await auth.login(form.username, form.password)
    const target = String(route.query.redirect || '/')
    await router.replace(target.startsWith('/') && !target.startsWith('//') ? target : '/')
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    loading.value = false
  }
}
</script>
<template>
  <div class="login-page">
    <section class="login-story">
      <div class="brand">
        <span class="brand-symbol"><ShieldCheck :size="27" /></span>
        <span>
          <strong>ContractMind</strong>
          <small>SMART CONTRACT REVIEW</small>
        </span>
      </div>
      <div class="login-story-main">
        <span class="eyebrow light">ENTERPRISE LEGAL INTELLIGENCE</span>
        <h1>
          让每一次签署，
          <br />
          都有清晰的依据。
        </h1>
        <p>
          从合同原文到风险洞察。
          <br />
          为企业法务构建可解释、可追溯的智能审核工作台。
        </p>
        <div class="login-document">
          <div class="document-top">
            <FileSearch :size="23" />
            <span>合同审核流程</span>
            <span class="document-chip">全流程覆盖</span>
          </div>
          <div class="document-lines">
            <i></i>
            <i></i>
            <i></i>
          </div>
          <div class="login-flow">
            <div>
              <ScanLine :size="21" />
              <span>识别与解析</span>
            </div>
            <ArrowRight :size="18" />
            <div>
              <Scale :size="21" />
              <span>风险与证据</span>
            </div>
            <ArrowRight :size="18" />
            <div>
              <ShieldCheck :size="21" />
              <span>人工复核</span>
            </div>
          </div>
        </div>
        <div class="login-features">
          <span>企业规则 + 大模型</span>
          <span>扫描件 OCR</span>
          <span>多轮合同问答</span>
        </div>
      </div>
      <p class="login-story-footer">基于大模型的企业合同智能审核与风险预警系统</p>
    </section>
    <section class="login-form-area">
      <div class="login-form-box">
        <span class="eyebrow">WELCOME TO YOUR WORKSPACE</span>
        <h2>登录工作台</h2>
        <p class="muted">继续你的合同审核工作</p>
        <el-alert v-if="error" :title="error" type="error" show-icon :closable="false" class="mb-24" />
        <el-form
          ref="formRef"
          :model="form"
          :rules="rules"
          label-position="top"
          size="large"
          @submit.prevent="submit"
        >
          <el-form-item label="用户名" prop="username">
            <el-input v-model="form.username" placeholder="输入你的用户名" autocomplete="username" />
          </el-form-item>
          <el-form-item label="密码" prop="password">
            <el-input
              v-model="form.password"
              type="password"
              show-password
              placeholder="输入你的密码"
              autocomplete="current-password"
              @keyup.enter="submit"
            />
          </el-form-item>
          <el-button type="primary" :loading="loading" class="login-submit" @click="submit">
            登录工作台
            <ArrowRight :size="18" />
          </el-button>
        </el-form>
        <div class="login-secure">
          <LockKeyhole :size="15" />
          <span>账号由项目管理员配置，登录信息经加密校验。</span>
        </div>
      </div>
      <p class="login-legal">辅助合同审核，不替代专业法务意见。</p>
    </section>
  </div>
</template>

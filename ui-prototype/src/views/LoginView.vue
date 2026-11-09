<script setup lang="ts">
import { ref } from 'vue'
import { ArrowRight, Check, Eye, EyeOff, FileCheck2, ScanSearch, ShieldCheck, Sparkles } from 'lucide-vue-next'

const emit = defineEmits<{ login: [] }>()
const username = ref('admin')
const password = ref('Demo@2026!')
const showPassword = ref(false)
const loading = ref(false)

function login() {
  loading.value = true
  window.setTimeout(() => {
    loading.value = false
    emit('login')
  }, 650)
}
</script>

<template>
  <main class="login-page">
    <section class="login-story" aria-labelledby="login-story-title">
      <div class="login-brand"><ShieldCheck :size="21" /><strong>ContractMind</strong><span>A24 · LEGAL AI</span></div>
      <div class="story-copy">
        <p class="eyebrow light">ENTERPRISE LEGAL INTELLIGENCE</p>
        <h1 id="login-story-title">让每一项合同风险<br /><em>都有证据可循</em></h1>
        <p>大模型语义分析、规则引擎与企业标准条款协同工作，把复杂合同转化为可定位、可解释、可执行的审核结论。</p>
        <div class="story-flow" aria-label="系统能力流程">
          <div><span><ScanSearch :size="19" /></span><strong>多模态解析</strong><small>DOCX · PDF · 扫描件</small></div>
          <i></i>
          <div><span><Sparkles :size="19" /></span><strong>混合智能审核</strong><small>LLM · Rules · Standards</small></div>
          <i></i>
          <div><span><FileCheck2 :size="19" /></span><strong>可解释报告</strong><small>证据 · 影响 · 建议</small></div>
        </div>
      </div>
      <div class="story-foot">
        <span><Check :size="15" />企业数据本地留存</span>
        <span><Check :size="15" />全流程版本可追溯</span>
        <span><Check :size="15" />审核结论人工可复核</span>
      </div>
    </section>

    <section class="login-panel" aria-labelledby="login-title">
      <form class="login-card" @submit.prevent="login">
        <div class="mobile-brand"><ShieldCheck :size="22" /><strong>ContractMind</strong></div>
        <p class="eyebrow">SECURE WORKSPACE</p>
        <h2 id="login-title">欢迎回到合同智能工作台</h2>
        <p class="form-intro">登录企业空间，继续处理待审核合同与风险复核。</p>

        <label class="field-label" for="username">企业账号</label>
        <div class="input-shell"><input id="username" v-model="username" autocomplete="username" /></div>

        <div class="password-row"><label class="field-label" for="password">登录密码</label><button type="button">忘记密码</button></div>
        <div class="input-shell password-input">
          <input id="password" v-model="password" :type="showPassword ? 'text' : 'password'" autocomplete="current-password" />
          <button type="button" :aria-label="showPassword ? '隐藏密码' : '显示密码'" @click="showPassword = !showPassword">
            <EyeOff v-if="showPassword" :size="18" /><Eye v-else :size="18" />
          </button>
        </div>

        <label class="remember"><input type="checkbox" checked /><span>保持登录状态</span><small>仅限可信设备</small></label>
        <button class="primary-button login-submit" type="submit" :disabled="loading">
          <span>{{ loading ? '正在进入工作台…' : '进入企业空间' }}</span><ArrowRight v-if="!loading" :size="18" />
        </button>

        <div class="demo-account"><ShieldCheck :size="17" /><span><strong>比赛演示账号已预填</strong><small>静态原型不会发送账号或合同数据</small></span></div>
      </form>
      <p class="login-legal">登录即表示你已阅读企业数据使用与安全规范 · ContractMind 2026</p>
    </section>
  </main>
</template>

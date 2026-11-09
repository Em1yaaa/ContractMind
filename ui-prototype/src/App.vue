<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import {
  Bell,
  BookOpenCheck,
  Bot,
  ChevronDown,
  CircleHelp,
  ClipboardCheck,
  FileSearch,
  Files,
  LayoutDashboard,
  Library,
  MessageSquareText,
  Search,
  Settings2,
  ShieldCheck,
  Sparkles,
  UploadCloud,
} from 'lucide-vue-next'

import ChatView from './views/ChatView.vue'
import ContractsView from './views/ContractsView.vue'
import DashboardView from './views/DashboardView.vue'
import KnowledgeView from './views/KnowledgeView.vue'
import LoginView from './views/LoginView.vue'
import ReviewDetailView from './views/ReviewDetailView.vue'
import UploadView from './views/UploadView.vue'

type RouteName = 'login' | 'dashboard' | 'upload' | 'contracts' | 'review' | 'chat' | 'knowledge'

const route = ref<RouteName>('dashboard')
const toast = ref('')
let toastTimer: number | undefined

const navGroups = [
  {
    label: '审核工作区',
    items: [
      { id: 'dashboard', label: '智能工作台', icon: LayoutDashboard },
      { id: 'upload', label: '合同智能审核', icon: UploadCloud },
      { id: 'contracts', label: '合同中心', icon: Files, badge: '128' },
      { id: 'review', label: '审核详情', icon: FileSearch, badge: '9' },
    ],
  },
  {
    label: '智能与知识',
    items: [
      { id: 'chat', label: 'AI 合同问答', icon: MessageSquareText },
      { id: 'knowledge', label: '规则与标准库', icon: Library },
    ],
  },
]

const viewMap = {
  dashboard: DashboardView,
  upload: UploadView,
  contracts: ContractsView,
  review: ReviewDetailView,
  chat: ChatView,
  knowledge: KnowledgeView,
}

const pageMeta: Record<Exclude<RouteName, 'login'>, { eyebrow: string; title: string }> = {
  dashboard: { eyebrow: 'INTELLIGENCE CONSOLE', title: '智能工作台' },
  upload: { eyebrow: 'NEW REVIEW', title: '合同智能审核' },
  contracts: { eyebrow: 'CONTRACT WORKSPACE', title: '合同中心' },
  review: { eyebrow: 'EXPLAINABLE REVIEW', title: '审核详情' },
  chat: { eyebrow: 'CONTRACT COPILOT', title: 'AI 合同问答' },
  knowledge: { eyebrow: 'GOVERNANCE CENTER', title: '规则与标准库' },
}

const currentView = computed(() => (route.value === 'login' ? null : viewMap[route.value]))
const currentMeta = computed(() => (route.value === 'login' ? null : pageMeta[route.value]))

function syncRoute() {
  const value = window.location.hash.replace(/^#\/?/, '').split('?')[0] as RouteName
  route.value = value in viewMap || value === 'login' ? value : 'dashboard'
}

function navigate(target: string) {
  window.location.hash = `/${target}`
}

function announce(message: string) {
  toast.value = message
  window.clearTimeout(toastTimer)
  toastTimer = window.setTimeout(() => (toast.value = ''), 3200)
}

onMounted(() => {
  if (!window.location.hash) window.location.hash = '/dashboard'
  syncRoute()
  window.addEventListener('hashchange', syncRoute)
})

onBeforeUnmount(() => {
  window.removeEventListener('hashchange', syncRoute)
  window.clearTimeout(toastTimer)
})
</script>

<template>
  <a v-if="route !== 'login'" class="skip-link" href="#main-content">跳到主要内容</a>
  <LoginView v-if="route === 'login'" @login="navigate('dashboard')" />

  <div v-else class="app-shell">
    <aside class="sidebar" aria-label="主导航">
      <button class="brand" type="button" aria-label="返回智能工作台" @click="navigate('dashboard')">
        <span class="brand-mark"><ShieldCheck :size="22" aria-hidden="true" /></span>
        <span>
          <strong>ContractMind</strong>
          <small>企业合同智能审核</small>
        </span>
      </button>

      <div class="workspace-switcher">
        <span class="workspace-avatar">澄</span>
        <span class="workspace-copy">
          <small>当前企业空间</small>
          <strong>澄川智造 · 法务部</strong>
        </span>
        <ChevronDown :size="16" aria-hidden="true" />
      </div>

      <nav class="nav-groups">
        <section v-for="group in navGroups" :key="group.label" class="nav-group">
          <p>{{ group.label }}</p>
          <button
            v-for="item in group.items"
            :key="item.id"
            type="button"
            class="nav-item"
            :class="{ active: route === item.id }"
            :aria-current="route === item.id ? 'page' : undefined"
            @click="navigate(item.id)"
          >
            <component :is="item.icon" :size="18" :stroke-width="1.8" aria-hidden="true" />
            <span>{{ item.label }}</span>
            <em v-if="item.badge">{{ item.badge }}</em>
          </button>
        </section>
      </nav>

      <div class="engine-card">
        <div class="engine-head">
          <span class="status-dot"></span>
          <span>智能引擎运行中</span>
          <Sparkles :size="15" aria-hidden="true" />
        </div>
        <div class="engine-meter"><span></span></div>
        <div class="engine-meta"><span>Qwen + Rules</span><strong>正常</strong></div>
        <div class="engine-meta"><span>OCR / Vision</span><strong>就绪</strong></div>
      </div>

      <button class="sidebar-user" type="button" @click="navigate('login')">
        <span class="user-avatar">陈</span>
        <span><strong>陈明</strong><small>企业管理员</small></span>
        <Settings2 :size="16" aria-hidden="true" />
      </button>
    </aside>

    <div class="workspace">
      <header class="topbar">
        <div class="page-identity">
          <span>{{ currentMeta?.eyebrow }}</span>
          <strong>{{ currentMeta?.title }}</strong>
        </div>
        <label class="global-search">
          <Search :size="17" aria-hidden="true" />
          <span class="sr-only">全局搜索</span>
          <input type="search" placeholder="搜索合同、主体或风险…" />
          <kbd>⌘ K</kbd>
        </label>
        <div class="top-actions">
          <span class="prototype-chip">静态演示原型</span>
          <button class="icon-button" type="button" aria-label="帮助中心" @click="announce('帮助中心内容已准备')"><CircleHelp :size="19" /></button>
          <button class="icon-button has-alert" type="button" aria-label="通知，3条未读" @click="announce('当前有 3 份合同待人工复核')"><Bell :size="19" /></button>
          <button class="avatar-button" type="button" aria-label="打开用户菜单" @click="announce('企业管理员 · 陈明')">陈</button>
        </div>
      </header>

      <main id="main-content" class="main-content" tabindex="-1">
        <Transition name="page" mode="out-in">
          <component :is="currentView" :key="route" @navigate="navigate" @notify="announce" />
        </Transition>
      </main>
    </div>
  </div>

  <Transition name="toast">
    <div v-if="toast" class="toast" role="status">
      <ClipboardCheck :size="18" aria-hidden="true" />
      <span>{{ toast }}</span>
    </div>
  </Transition>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  LayoutDashboard,
  ScanText,
  Files,
  BookOpen,
  ShieldCheck,
  MessageSquareText,
  Tags,
  Settings,
  Search,
  Menu,
  LogOut,
  ChevronRight,
  CircleHelp,
  Cpu,
  BriefcaseBusiness,
  Inbox,
  Users,
  ScrollText,
} from 'lucide-vue-next'
import { useAuthStore } from '../stores/auth'
import { useSystemStore } from '../stores/system'
import { roleLabels } from '../utils/format'
import type { Role } from '../types'
import ModelSwitcher from '../components/ModelSwitcher.vue'
import NotificationCenter from '../components/NotificationCenter.vue'
const route = useRoute(),
  router = useRouter(),
  auth = useAuthStore(),
  system = useSystemStore()
const open = ref(false),
  search = ref(''),
  offline = ref(!navigator.onLine)
const immersive = computed(
  () => route.name === 'compute-dashboard' || route.name === 'operations-board',
)
type NavItem = { path: string; label: string; icon: unknown; roles?: Role[] }
const navigationAll: NavItem[] = [
  { path: '/', label: '算力资源大屏', icon: Cpu, roles: ['ADMIN'] },
  { path: '/overview', label: '业务总览', icon: LayoutDashboard },
  { path: '/review', label: '提交合同', icon: ScanText, roles: ['BUSINESS', 'ADMIN'] },
  { path: '/pool', label: '共享审核池', icon: Inbox, roles: ['REVIEWER', 'ADMIN'] },
  { path: '/contracts', label: '合同管理', icon: Files },
  { path: '/libraries', label: '规则与条款库', icon: BookOpen },
  { path: '/chat', label: 'AI 合同助手', icon: MessageSquareText },
  { path: '/feedback', label: '反馈数据', icon: Tags, roles: ['ADMIN', 'REVIEWER'] },
  { path: '/users', label: '用户与角色', icon: Users, roles: ['ADMIN'] },
  { path: '/audit-logs', label: '操作日志', icon: ScrollText, roles: ['ADMIN'] },
  { path: '/settings', label: '系统设置', icon: Settings, roles: ['ADMIN'] },
]
const navigation = computed(() => {
  const role = auth.user?.role
  return navigationAll.filter((item) => !item.roles || (role && item.roles.includes(role)))
})
const roleName = computed(() =>
  auth.user ? roleLabels[auth.user.role] || auth.user.role : '未登录',
)
function isActive(path: string) {
  return path === '/' ? route.path === '/' : route.path.startsWith(path)
}
function searchContracts() {
  if (search.value.trim()) {
    void router.push({ path: '/contracts', query: { q: search.value.trim() } })
    search.value = ''
  }
}
async function logout() {
  await auth.logout()
  await router.replace('/login')
}
function connection() {
  offline.value = !navigator.onLine
}
let interval: ReturnType<typeof setInterval>
onMounted(() => {
  void system.refresh()
  interval = setInterval(() => {
    void system.refresh()
  }, 60000)
  window.addEventListener('online', connection)
  window.addEventListener('offline', connection)
})
onBeforeUnmount(() => {
  clearInterval(interval)
  window.removeEventListener('online', connection)
  window.removeEventListener('offline', connection)
})
</script>
<template>
  <div class="app-shell" :class="{ 'compute-mode': immersive }">
    <a class="skip-link" href="#main-content">跳转到主内容</a>
    <button v-if="open" class="sidebar-scrim" aria-label="关闭导航" @click="open = false"></button>
    <aside class="sidebar" :class="{ open }">
      <router-link to="/" class="brand" aria-label="SmartContractReview 首页">
        <span class="brand-symbol"><ShieldCheck :size="25" /></span>
        <span>
          <strong>ContractMind</strong>
        </span>
      </router-link>
      <div class="workspace-label">
        企业法务工作台
      </div>
      <nav aria-label="主要导航">
        <router-link
          v-for="item in navigation"
          :key="item.path"
          :to="item.path"
          :class="['nav-link', { active: isActive(item.path) }]"
          :aria-current="isActive(item.path) ? 'page' : undefined"
          @click="open = false"
        >
          <component :is="item.icon" :size="19" />
          <span>{{ item.label }}</span>
          <ChevronRight v-if="isActive(item.path)" :size="14" class="nav-arrow" />
        </router-link>
      </nav>
      <div class="sidebar-bottom">
        <div class="model-indicator">
          <span class="status-dot" :class="{ offline: system.error }" />
          <div>
            <strong>
              {{
                system.status?.llm.mock
                  ? 'Mock 离线演示'
                  : system.status?.llm.model || '模型状态待检查'
              }}
            </strong>
            <small>
              {{
                system.status?.llm.mock ? '演示环境 · 不产生 API 费用' : '企业合同智能审核引擎'
              }}
            </small>
          </div>
        </div>
        <router-link v-if="auth.isAdmin" to="/settings" class="help-link">
          <CircleHelp :size="16" />
          配置与运行检查
          <ChevronRight :size="14" />
        </router-link>
        <div class="sidebar-version">
          SmartContractReview
          <span>v1.0</span>
        </div>
      </div>
    </aside>
    <div class="app-body">
      <header class="app-header">
        <div class="header-location">
          <button class="icon-button mobile-menu" aria-label="打开导航" @click="open = !open">
            <Menu :size="22" />
          </button>
          <span class="muted">工作空间</span>
          <ChevronRight :size="14" />
          <strong>{{ route.meta.title }}</strong>
          <nav v-if="auth.isAdmin" class="workspace-switch" aria-label="工作空间切换">
            <router-link to="/" :class="{ active: route.name === 'compute-dashboard' }" aria-label="算力大屏">
              <Cpu :size="15" />
              <span>算力大屏</span>
            </router-link>
            <router-link to="/overview" :class="{ active: route.name === 'dashboard' }" aria-label="业务工作台">
              <BriefcaseBusiness :size="15" />
              <span>业务工作台</span>
            </router-link>
          </nav>
          <nav v-else class="workspace-switch" aria-label="工作空间切换">
            <router-link to="/board" :class="{ active: route.name === 'operations-board' }" aria-label="业务大屏">
              <Cpu :size="15" />
              <span>业务大屏</span>
            </router-link>
            <router-link to="/overview" :class="{ active: route.name === 'dashboard' }" aria-label="业务工作台">
              <BriefcaseBusiness :size="15" />
              <span>业务工作台</span>
            </router-link>
          </nav>
        </div>
        <div class="header-actions">
          <ModelSwitcher v-if="auth.can('ADMIN', 'REVIEWER')" compact />
          <form class="global-search" @submit.prevent="searchContracts">
            <Search :size="17" />
            <input v-model="search" aria-label="全局搜索合同" placeholder="搜索合同名称..." maxlength="100" />
            <kbd>↵</kbd>
          </form>
          <router-link v-if="auth.isAdmin" to="/settings" class="header-system">
            <span class="status-dot" :class="{ offline: system.error || offline }" />
            {{ offline ? '网络离线' : system.error ? '连接异常' : '系统运行中' }}
          </router-link>
          <NotificationCenter />
          <el-dropdown @command="logout">
            <button class="user-control">
              <span class="avatar">{{ auth.user?.display_name.slice(0, 1) || '法' }}</span>
              <span>
                {{ auth.user?.display_name }}
                <small>{{ roleName }}</small>
              </span>
            </button>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item command="logout">
                  <LogOut :size="15" />
                  退出登录
                </el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </div>
      </header>
      <div v-if="offline" class="offline-banner" role="status">
        当前网络离线。若本机服务仍运行，Mock 审核与本地 OCR 可继续使用。
      </div>
      <main id="main-content" tabindex="-1" class="main-content" :class="{ 'compute-content': immersive }">
        <router-view v-slot="{ Component }">
          <transition name="workspace-route" mode="out-in">
            <component :is="Component" :key="route.path" />
          </transition>
        </router-view>
      </main>
      <footer v-if="!immersive" class="app-footer">
        <span>SmartContractReview · 企业合同智能审核与风险预警系统</span>
        <span>所有审核结论均需专业法务确认</span>
      </footer>
    </div>
  </div>
</template>

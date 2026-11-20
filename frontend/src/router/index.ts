import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '../stores/auth'
import type { Role } from '../types'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    {
      path: '/login',
      name: 'login',
      component: () => import('../views/LoginView.vue'),
      meta: { public: true, title: '登录' },
    },
    {
      path: '/',
      component: () => import('../layouts/AppLayout.vue'),
      children: [
        {
          path: '',
          name: 'compute-dashboard',
          component: () => import('../views/ComputeDashboardView.vue'),
          meta: { title: '算力资源大屏', roles: ['ADMIN'] as Role[] },
        },
        {
          path: 'overview',
          name: 'dashboard',
          component: () => import('../views/DashboardView.vue'),
          meta: { title: '业务总览' },
        },
        {
          path: 'board',
          name: 'operations-board',
          component: () => import('../views/OperationsBoardView.vue'),
          meta: { title: '业务大屏' },
        },
        {
          path: 'review',
          component: () => import('../views/UploadView.vue'),
          meta: { title: '合同智能审核', roles: ['BUSINESS', 'ADMIN'] as Role[] },
        },
        {
          path: 'contracts',
          component: () => import('../views/ContractsView.vue'),
          meta: { title: '合同管理' },
        },
        {
          path: 'contracts/:id',
          component: () => import('../views/ContractDetailView.vue'),
          meta: { title: '合同审核工作台' },
        },
        {
          path: 'pool',
          component: () => import('../views/ReviewPoolView.vue'),
          meta: { title: '共享审核池', roles: ['REVIEWER', 'ADMIN'] as Role[] },
        },
        {
          path: 'libraries',
          component: () => import('../views/LibrariesView.vue'),
          meta: { title: '规则与条款库' },
        },
        { path: 'risk-rules', redirect: { path: '/libraries', query: { tab: 'rules' } } },
        { path: 'standard-clauses', redirect: { path: '/libraries', query: { tab: 'standards' } } },
        { path: 'risk-suggestions', redirect: { path: '/libraries', query: { tab: 'suggestions' } } },
        { path: 'chat', component: () => import('../views/ChatView.vue'), meta: { title: 'AI 合同助手' } },
        {
          path: 'feedback',
          component: () => import('../views/FeedbackView.vue'),
          meta: { title: '反馈数据', roles: ['ADMIN', 'REVIEWER'] as Role[] },
        },
        {
          path: 'users',
          component: () => import('../views/UsersView.vue'),
          meta: { title: '用户与角色', roles: ['ADMIN'] as Role[] },
        },
        {
          path: 'audit-logs',
          component: () => import('../views/AuditLogsView.vue'),
          meta: { title: '操作日志', roles: ['ADMIN'] as Role[] },
        },
        {
          path: 'settings',
          component: () => import('../views/SettingsView.vue'),
          meta: { title: '系统设置', roles: ['ADMIN'] as Role[] },
        },
      ],
    },
    { path: '/:pathMatch(.*)*', redirect: '/' },
  ],
})
router.beforeEach(async (to) => {
  const auth = useAuthStore()
  if (to.meta.public) return true
  if (!auth.token) return { name: 'login', query: { redirect: to.fullPath } }
  if (!auth.user) {
    try {
      await auth.loadUser()
    } catch {
      auth.clear()
      return { name: 'login' }
    }
  }
  const allowed = to.meta.roles as Role[] | undefined
  if (allowed && auth.user && !allowed.includes(auth.user.role)) {
    return { path: '/overview' }
  }
  document.title = `${String(to.meta.title || '工作台')} · SmartContractReview`
  return true
})
window.addEventListener('scr:unauthorized', () => {
  useAuthStore().clear()
  if (router.currentRoute.value.path !== '/login') void router.replace('/login')
})
export default router

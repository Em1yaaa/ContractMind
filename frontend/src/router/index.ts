import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '../stores/auth'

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
          meta: { title: '算力资源大屏' },
        },
        {
          path: 'overview',
          name: 'dashboard',
          component: () => import('../views/DashboardView.vue'),
          meta: { title: '智能总览' },
        },
        {
          path: 'review',
          component: () => import('../views/UploadView.vue'),
          meta: { title: '合同智能审核' },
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
          path: 'risk-rules',
          component: () => import('../views/RiskRulesView.vue'),
          meta: { title: '风险规则库' },
        },
        {
          path: 'standard-clauses',
          component: () => import('../views/StandardClausesView.vue'),
          meta: { title: '标准条款库' },
        },
        { path: 'chat', component: () => import('../views/ChatView.vue'), meta: { title: 'AI 合同助手' } },
        {
          path: 'feedback',
          component: () => import('../views/FeedbackView.vue'),
          meta: { title: '反馈数据' },
        },
        {
          path: 'evaluation',
          component: () => import('../views/EvaluationView.vue'),
          meta: { title: '模型评测' },
        },
        {
          path: 'settings',
          component: () => import('../views/SettingsView.vue'),
          meta: { title: '系统设置' },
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
  document.title = `${String(to.meta.title || '工作台')} · SmartContractReview`
  return true
})
window.addEventListener('scr:unauthorized', () => {
  useAuthStore().clear()
  if (router.currentRoute.value.path !== '/login') void router.replace('/login')
})
export default router

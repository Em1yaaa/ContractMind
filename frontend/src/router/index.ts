import { createRouter, createWebHistory } from 'vue-router'
import { pinia } from '../stores'
import { useAuthStore } from '../stores/auth'
import LoginView from '../views/LoginView.vue'
import DashboardView from '../views/DashboardView.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', redirect: '/dashboard' },
    { path: '/login', name: 'login', component: LoginView, meta: { guestOnly: true } },
    {
      path: '/dashboard',
      name: 'dashboard',
      component: DashboardView,
      meta: { requiresAuth: true },
    },
    {
      path: '/contracts',
      name: 'contracts',
      component: () => import('../views/ContractsView.vue'),
      meta: { requiresAuth: true },
    },
    {
      path: '/contracts/:id/audit',
      name: 'contract-audit',
      component: () => import('../views/ContractAuditView.vue'),
      meta: { requiresAuth: true },
    },
    {
      path: '/admin/audit-tasks',
      name: 'admin-audit-tasks',
      component: () => import('../views/AdminAuditTasksView.vue'),
      meta: { requiresAuth: true, adminOnly: true },
    },
    {
      path: '/admin/standard-clauses',
      name: 'admin-standard-clauses',
      component: () => import('../views/AdminStandardClausesView.vue'),
      meta: { requiresAuth: true, adminOnly: true },
    },
  ],
})

router.beforeEach(async (to) => {
  const auth = useAuthStore(pinia)
  if (auth.token && !auth.user) {
    await auth.restoreSession()
  }
  if (to.meta.requiresAuth && !auth.isAuthenticated) {
    return { name: 'login', query: { redirect: to.fullPath } }
  }
  if (to.meta.guestOnly && auth.isAuthenticated) {
    return { name: 'dashboard' }
  }
  if (to.meta.adminOnly && auth.user?.roleCode !== 'ADMIN') return { name: 'dashboard' }
  return true
})

export default router

import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { api } from '../api/client'
import type { Role, User } from '../types'

export const useAuthStore = defineStore('auth', () => {
  const token = ref(localStorage.getItem('scr_token') || '')
  const user = ref<User | null>(null)
  const role = computed<Role | ''>(() => user.value?.role || '')
  const isAdmin = computed(() => role.value === 'ADMIN')
  const isBusiness = computed(() => role.value === 'BUSINESS')
  const isReviewer = computed(() => role.value === 'REVIEWER')
  const isApprover = computed(() => role.value === 'APPROVER')
  function can(...roles: Role[]) {
    return Boolean(role.value) && roles.includes(role.value as Role)
  }
  async function login(username: string, password: string) {
    const { data } = await api.post<{ access_token: string; user: User }>('/auth/login', {
      username,
      password,
    })
    token.value = data.access_token
    user.value = data.user
    localStorage.setItem('scr_token', data.access_token)
  }
  async function loadUser() {
    user.value = (await api.get<User>('/auth/me')).data
  }
  function clear() {
    token.value = ''
    user.value = null
    localStorage.removeItem('scr_token')
    sessionStorage.removeItem('scr_llm_provider')
    sessionStorage.removeItem('scr_llm_session')
  }
  async function logout() {
    try {
      await api.post('/auth/logout')
    } finally {
      clear()
    }
  }
  return { token, user, role, isAdmin, isBusiness, isReviewer, isApprover, can, login, loadUser, logout, clear }
})

import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import { getCurrentUser, login, type CurrentUser, type LoginRequest } from '../services/auth'
import { TOKEN_KEY } from '../services/http'

const USER_KEY = 'contractmind_user'

function readStoredUser(): CurrentUser | null {
  const value = sessionStorage.getItem(USER_KEY)
  if (!value) return null
  try {
    const parsed = JSON.parse(value) as Partial<CurrentUser>
    const allowedRoles = ['ADMIN', 'LAW_USER', 'USER']
    if (
      typeof parsed.id !== 'number' ||
      typeof parsed.username !== 'string' ||
      typeof parsed.displayName !== 'string' ||
      typeof parsed.roleCode !== 'string' ||
      !allowedRoles.includes(parsed.roleCode)
    ) {
      sessionStorage.removeItem(USER_KEY)
      return null
    }
    return parsed as CurrentUser
  } catch {
    sessionStorage.removeItem(USER_KEY)
    return null
  }
}

export const useAuthStore = defineStore('auth', () => {
  const token = ref(sessionStorage.getItem(TOKEN_KEY))
  const user = ref<CurrentUser | null>(readStoredUser())
  const isAuthenticated = computed(() => Boolean(token.value && user.value))

  async function signIn(request: LoginRequest) {
    const result = await login(request)
    token.value = result.accessToken
    user.value = result.user
    sessionStorage.setItem(TOKEN_KEY, result.accessToken)
    sessionStorage.setItem(USER_KEY, JSON.stringify(result.user))
  }

  async function restoreSession() {
    if (!token.value) return false
    try {
      user.value = await getCurrentUser()
      sessionStorage.setItem(USER_KEY, JSON.stringify(user.value))
      return true
    } catch {
      signOut()
      return false
    }
  }

  function signOut() {
    token.value = null
    user.value = null
    sessionStorage.removeItem(TOKEN_KEY)
    sessionStorage.removeItem(USER_KEY)
  }

  return { token, user, isAuthenticated, signIn, signOut, restoreSession }
})

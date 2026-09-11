import { defineStore } from 'pinia'
import { ref } from 'vue'
import { api, errorMessage } from '../api/client'
import type { SystemStatus } from '../types'

export const useSystemStore = defineStore('system', () => {
  const status = ref<SystemStatus | null>(null)
  const error = ref('')
  const loading = ref(false)
  async function refresh() {
    loading.value = true
    try {
      status.value = (await api.get<SystemStatus>('/system/status')).data
      error.value = ''
    } catch (e) {
      error.value = errorMessage(e)
    } finally {
      loading.value = false
    }
  }
  return { status, error, loading, refresh }
})

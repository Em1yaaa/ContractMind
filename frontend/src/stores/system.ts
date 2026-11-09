import { defineStore } from 'pinia'
import { computed, onScopeDispose, ref } from 'vue'
import { api, errorMessage, loadModelProfiles } from '../api/client'
import type { ModelProfiles, ModelProvider, SystemStatus } from '../types'

export const useSystemStore = defineStore('system', () => {
  const status = ref<SystemStatus | null>(null)
  const error = ref('')
  const loading = ref(false)
  const models = ref<ModelProfiles | null>(null)
  const switching = ref(false)
  const switchError = ref('')
  const switchNotice = ref('')
  const selectedProvider = computed(() => status.value?.settings.provider || models.value?.default_provider || '')
  function resetModel(event: Event) {
    const { profiles, notice } = (event as CustomEvent<{ profiles: ModelProfiles; notice: string }>).detail
    models.value = profiles
    status.value = null
    switchNotice.value = notice
    switchError.value = ''
  }
  window.addEventListener('scr:model-reset', resetModel)
  onScopeDispose(() => window.removeEventListener('scr:model-reset', resetModel))
  let revision = 0
  async function refresh() {
    if (switching.value) return
    const current = ++revision
    loading.value = true
    try {
      const profiles = await loadModelProfiles()
      if (current !== revision) return
      models.value = profiles
      const { data } = await api.get<SystemStatus>('/system/status')
      if (current !== revision) return
      status.value = data
      error.value = ''
    } catch (e) {
      if (current === revision) error.value = errorMessage(e)
    } finally {
      if (current === revision) loading.value = false
    }
  }
  async function selectModel(provider: ModelProvider) {
    if (switching.value || provider === selectedProvider.value) return
    const current = ++revision
    switching.value = true
    loading.value = false
    switchError.value = ''
    switchNotice.value = ''
    try {
      models.value = await loadModelProfiles()
      const { data } = await api.get<SystemStatus>('/system/status', {
        headers: { 'X-LLM-Provider': provider },
      })
      if (data.settings.provider !== provider) throw new Error('服务端未确认所选模型，已保留原模型。请刷新后重试。')
      if (data.llm.status !== 'CONNECTED' && provider !== 'mock') {
        throw new Error('所选模型连接检查失败，已保留原模型。请检查服务状态后重试。')
      }
      if (current !== revision) return
      sessionStorage.setItem('scr_llm_provider', provider)
      status.value = data
      error.value = ''
      switchNotice.value = `已切换到 ${data.llm.model}，用于接下来提交的审核与问答。`
    } catch (e) {
      switchError.value = errorMessage(e)
    } finally {
      switching.value = false
    }
  }
  return { status, models, selectedProvider, switching, switchError, switchNotice, error, loading, refresh, selectModel }
})

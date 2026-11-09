import axios from 'axios'
import type { ModelProfiles } from '../types'

declare global {
  interface Window {
    __CONTRACTMIND_CONFIG__?: {
      apiBaseUrl?: string
      backendDocsUrl?: string
    }
  }
}

const runtimeConfig = window.__CONTRACTMIND_CONFIG__ || {}
const configuredApiBase = runtimeConfig.apiBaseUrl || import.meta.env.VITE_API_BASE_URL || '/api/v1'

export const api = axios.create({ baseURL: configuredApiBase, timeout: 120000 })
export const backendDocsUrl = runtimeConfig.backendDocsUrl || (import.meta.env.VITE_API_BASE_URL
  ? new URL('/docs', configuredApiBase).toString()
  : import.meta.env.VITE_BACKEND_DOCS_URL ||
    `${window.location.protocol}//${window.location.hostname}:8000/docs`)
// Catalog checks do not generate model output. Share concurrent checks in this tab.
let modelProfilesRequest: Promise<ModelProfiles> | null = null
export function loadModelProfiles(): Promise<ModelProfiles> {
  if (modelProfilesRequest) return modelProfilesRequest
  modelProfilesRequest = api.get<ModelProfiles>('/llm/models').then(({ data }) => {
    const saved = sessionStorage.getItem('scr_llm_provider')
    const unavailable = saved && !data.profiles.some(p => p.id === saved && p.configured)
    const restarted = data.server_session_id &&
      data.server_session_id !== sessionStorage.getItem('scr_llm_session')
    if (unavailable || restarted) {
      sessionStorage.removeItem('scr_llm_provider')
      window.dispatchEvent(new CustomEvent('scr:model-reset', { detail: {
        profiles: data,
        notice: unavailable
          ? '先前选择的模型已不可用，已恢复服务器默认模型。'
          : '服务已启动，已恢复默认模型；可手动切换千问 3.8。',
      } }))
    }
    if (data.server_session_id) sessionStorage.setItem('scr_llm_session', data.server_session_id)
    return data
  }).finally(() => { modelProfilesRequest = null })
  return modelProfilesRequest
}
api.interceptors.request.use(async (config) => {
  const token = localStorage.getItem('scr_token')
  if (token) config.headers.Authorization = `Bearer ${token}`
  // A server may restart while a tab is open: validate before any new model job.
  if (token && config.method === 'post' &&
      /\/(?:contracts\/\d+\/review|chat\/sessions\/\d+\/messages|llm\/test)$/.test(config.url || '')) {
    await loadModelProfiles()
  }
  const provider = sessionStorage.getItem('scr_llm_provider')
  if (provider && ['qwen', 'local', 'mock'].includes(provider) && !config.headers['X-LLM-Provider']) {
    config.headers['X-LLM-Provider'] = provider
  }
  return config
})
api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      localStorage.removeItem('scr_token')
      window.dispatchEvent(new Event('scr:unauthorized'))
    }
    return Promise.reject(error)
  },
)
export function errorMessage(error: unknown): string {
  if (axios.isAxiosError(error)) {
    const data = error.response?.data as { message?: string; request_id?: string } | undefined
    return (
      data?.message ||
      (error.code === 'ECONNABORTED'
        ? '请求超时，请稍后重试'
        : error.response
          ? '请求失败，请稍后重试'
          : '无法连接服务，请检查后端和网络')
    )
  }
  return error instanceof Error ? error.message : '操作失败，请重试'
}
export async function download(path: string, filename: string) {
  const response = await api.get(path, { responseType: 'blob' })
  const url = URL.createObjectURL(response.data)
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = filename
  anchor.click()
  window.setTimeout(() => URL.revokeObjectURL(url), 1000)
}

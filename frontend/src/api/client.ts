import axios from 'axios'

export const api = axios.create({ baseURL: import.meta.env.VITE_API_BASE_URL || '/api/v1', timeout: 120000 })
api.interceptors.request.use((config) => {
  const token = localStorage.getItem('scr_token')
  if (token) config.headers.Authorization = `Bearer ${token}`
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

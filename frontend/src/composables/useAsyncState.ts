import { ref } from 'vue'
import { errorMessage } from '../api/client'

export function useAsyncState() {
  const loading = ref(false),
    error = ref('')
  async function execute<T>(action: () => Promise<T>): Promise<T | undefined> {
    loading.value = true
    error.value = ''
    try {
      return await action()
    } catch (e) {
      error.value = errorMessage(e)
      return undefined
    } finally {
      loading.value = false
    }
  }
  return { loading, error, execute }
}

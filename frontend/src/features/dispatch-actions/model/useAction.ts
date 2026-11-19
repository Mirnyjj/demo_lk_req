import { ref } from 'vue'
import { ApiError } from '@/shared/api'
import { useStaff } from '@/entities/session'

export function useAction(refresh: () => void) {
  const staff = useStaff()
  const busy = ref(false)
  const error = ref('')
  async function run<T>(operation: () => Promise<T>, onSuccess?: (result: T) => void) {
    if (busy.value) return
    busy.value = true
    error.value = ''
    try {
      const result = await operation()
      onSuccess?.(result)
      refresh()
      return true
    } catch (cause) {
      error.value = staff.handleError(cause)
      if (cause instanceof ApiError && cause.status === 409) refresh()
      return false
    } finally {
      busy.value = false
    }
  }
  return { run, busy, error }
}

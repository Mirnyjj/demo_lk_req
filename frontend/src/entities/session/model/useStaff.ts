import { defineStore } from 'pinia'
import { ref } from 'vue'
import { getStaff, login, logout, type Staff, ApiError, errorMessage } from '@/shared/api'

import { useResidentAccount } from './useResidentAccount'

export const useStaff = defineStore('staff', () => {
  const staff = ref<Staff | null>(null)
  const loading = ref(false)
  const error = ref('')
  const authRequired = ref(false)

  async function check() {
    staff.value = null
    await run(async () => {
      try {
        staff.value = await getStaff()
      } catch (cause) {
        if (cause instanceof ApiError && [401, 403].includes(cause.status)) staff.value = null
        else throw cause
      }
    })
  }

  async function signIn(username: string, password: string) {
    await run(async () => {
      staff.value = await login(username, password)
      useResidentAccount().setProfile(null)
      authRequired.value = false
    })
  }

  async function signOut() {
    await run(async () => {
      await logout()
      useResidentAccount().setProfile(null)
      staff.value = null
      authRequired.value = false
    })
  }

  function handleError(cause: unknown) {
    if (
      staff.value &&
      cause instanceof ApiError &&
      (cause.status === 401 || (cause.status === 403 && cause.payload.code === 'FORBIDDEN'))
    ) {
      authRequired.value = true
      staff.value = null
    }
    return errorMessage(cause)
  }

  async function run(action: () => Promise<void>) {
    if (loading.value) return
    error.value = ''
    loading.value = true
    try {
      await action()
    } catch (cause) {
      error.value = handleError(cause)
    } finally {
      loading.value = false
    }
  }

  return {
    staff,
    loading,
    error,
    authRequired,
    check,
    signIn,
    signOut,
    handleError,
  }
})

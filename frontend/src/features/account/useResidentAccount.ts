import { defineStore } from 'pinia'
import { ref } from 'vue'
import { accountWrite, getProfile, type Registration, type ResidentProfile } from '../../shared/accountApi'
import { ApiError, errorMessage } from '../../shared/http'

export const useResidentAccount = defineStore('resident-account', () => {
  const profile = ref<ResidentProfile | null>(null)
  const busy = ref(false)
  const error = ref('')

  async function check() {
    try {
      profile.value = await getProfile()
      return true
    } catch (cause) {
      profile.value = null
      if (!(cause instanceof ApiError && [401, 403].includes(cause.status))) error.value = errorMessage(cause)
      return false
    }
  }
  async function run(action: () => Promise<void>) {
    if (busy.value) return false
    busy.value = true
    error.value = ''
    try {
      await action()
      return true
    } catch (cause) {
      error.value = errorMessage(cause)
      return false
    } finally {
      busy.value = false
    }
  }
  const signIn = (username: string, password: string) =>
    run(async () => {
      profile.value = await accountWrite<ResidentProfile>('login', { username, password })
    })
  const register = (body: Registration) =>
    run(async () => {
      profile.value = await accountWrite<ResidentProfile>('register', body)
    })
  const signOut = () =>
    run(async () => {
      await accountWrite('logout', {})
      profile.value = null
    })
  return { profile, busy, error, check, signIn, register, signOut }
})

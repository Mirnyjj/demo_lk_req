import { defineStore } from 'pinia'
import { ref } from 'vue'
import {
  accountWrite,
  getResidentSession,
  type Registration,
  type ResidentProfile,
  ApiError,
  errorMessage,
} from '@/shared/api'

export function isResidentSessionError(cause: unknown) {
  return (
    cause instanceof ApiError &&
    (cause.status === 401 || (cause.status === 403 && cause.payload.code === 'RESIDENT_REQUIRED'))
  )
}

export const useResidentAccount = defineStore('resident-account', () => {
  const profile = ref<ResidentProfile | null>(null)
  const busy = ref(false)
  const error = ref('')
  const authRequired = ref(false)
  let generation = 0

  function setProfile(value: ResidentProfile | null) {
    generation++
    profile.value = value
    authRequired.value = false
  }

  async function check() {
    const version = ++generation
    try {
      const next = await getResidentSession()
      if (version !== generation) return !!profile.value
      setProfile(next)
      return next !== null
    } catch (cause) {
      if (version !== generation) return !!profile.value
      setProfile(null)
      if (!isResidentSessionError(cause)) error.value = errorMessage(cause)
      return false
    }
  }

  function handleError(cause: unknown) {
    const message = errorMessage(cause)
    if (isResidentSessionError(cause)) {
      setProfile(null)
      error.value = message
      authRequired.value = true
    }
    return message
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
      setProfile(await accountWrite<ResidentProfile>('login', { username, password }))
    })
  const register = (body: Registration) =>
    run(async () => {
      setProfile(await accountWrite<ResidentProfile>('register', body))
    })
  const signOut = () =>
    run(async () => {
      try {
        await accountWrite('logout', {})
      } catch (cause) {
        if (!isResidentSessionError(cause)) throw cause
      }
      setProfile(null)
    })
  return { profile, busy, error, authRequired, check, handleError, setProfile, signIn, register, signOut }
})

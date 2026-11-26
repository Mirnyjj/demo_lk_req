import { computed, ref } from 'vue'
import { isResidentSessionError } from '@/entities/session'
import {
  ApiError,
  csrfToken,
  errorMessage,
  request,
  type Address,
  type ReportInput,
  type ReportStatus,
  type Service,
} from '@/shared/api'

const day = 24 * 60 * 60 * 1000

type Attempt = {
  body: ReportInput
  key: string
  started: number
  address?: Address
}
type Confirmation = { service: Service; token: string }

function restore(storageKey: string): Attempt | null {
  try {
    const value = JSON.parse(sessionStorage.getItem(storageKey) || 'null') as Attempt | null
    return value?.key && value.body && Number.isFinite(value.started) ? value : null
  } catch {
    return null
  }
}

function save(storageKey: string, attempt: Attempt | null) {
  try {
    if (attempt) sessionStorage.setItem(storageKey, JSON.stringify(attempt))
    else sessionStorage.removeItem(storageKey)
  } catch {
    // Private browsing and embedded contexts may disable storage.
  }
}

export function useSubmission(accountId?: number, onSessionExpired?: (cause: unknown) => void) {
  const storageKey = 'heat-dispatcher.pending-report:' + (accountId ?? 'anonymous')
  const pending = ref<Attempt | null>(restore(storageKey))
  const busy = ref(false)
  const uncertainty = ref(Boolean(pending.value))
  const expired = ref(false)
  const error = ref('')
  const confirmation = ref<Confirmation | null>(null)
  const uncertain = computed(() => uncertainty.value && !!pending.value)

  function startNew() {
    if (busy.value) return
    pending.value = null
    uncertainty.value = false
    expired.value = false
    error.value = ''
    confirmation.value = null
    save(storageKey, null)
  }

  function retryExpired() {
    if (!pending.value || Date.now() - pending.value.started < day) return false
    expired.value = true
    error.value = 'Срок повтора истёк. Для отправки начните новое сообщение.'
    return true
  }

  async function send(body: ReportInput, address?: Address) {
    if (busy.value) return null
    error.value = ''
    const normalizedBody: ReportInput = {
      building_id: body.building_id,
      description: body.description.trim().replace(/\r\n?/g, '\n'),
      service: body.service,
      service_choice_confirmed: body.service_choice_confirmed,
      confirmation_token: body.confirmation_token,
    }
    if (retryExpired()) return null
    if (pending.value && JSON.stringify(normalizedBody) !== JSON.stringify(pending.value.body)) {
      error.value = 'Повторите исходную отправку, чтобы узнать её результат.'
      return null
    }

    busy.value = true
    confirmation.value = null
    let submitted = false
    try {
      const csrf = await csrfToken()
      if (retryExpired()) return null
      const attempt = pending.value || {
        key: crypto.randomUUID(),
        started: Date.now(),
        body: normalizedBody,
        address,
      }
      pending.value = attempt
      save(storageKey, attempt)
      submitted = true
      const result = await request<ReportStatus>('/public/reports', {
        method: 'POST',
        body: attempt.body,
        key: attempt.key,
        csrf,
      })
      if (!/^\/report\/[\w.-]+$/.test(result.status_url)) throw new Error('Invalid status URL')
      pending.value = null
      uncertainty.value = false
      save(storageKey, null)
      return result
    } catch (cause) {
      const code = cause instanceof ApiError ? cause.payload.code : undefined
      const sessionExpired = isResidentSessionError(cause)
      const knownFailure =
        submitted &&
        !sessionExpired &&
        cause instanceof ApiError &&
        cause.status < 500 &&
        (!uncertainty.value || (cause.status === 400 && code !== 'SESSION_REQUIRED')) &&
        code !== 'IDEMPOTENCY_CONFLICT'
      if (knownFailure) {
        pending.value = null
        uncertainty.value = false
        save(storageKey, null)
      } else if (pending.value) {
        uncertainty.value = true
      }
      if (sessionExpired) onSessionExpired?.(cause)
      if (submitted && cause instanceof ApiError && code === 'SERVICE_CONFIRMATION_REQUIRED') {
        const { suggested_service: service, confirmation_token: token } = cause.payload
        if (
          token &&
          service &&
          ['HEATING', 'HOT_WATER', 'POWER', 'COLD_WATER', 'WASTEWATER'].includes(service)
        ) {
          confirmation.value = { service: service as Service, token }
          return null
        }
      }
      error.value = uncertain.value
        ? 'Результат отправки пока неизвестен. Повторите ту же отправку.'
        : errorMessage(cause)
      return null
    } finally {
      busy.value = false
    }
  }

  return { pending, busy, uncertain, expired, confirmation, error, send, startNew }
}

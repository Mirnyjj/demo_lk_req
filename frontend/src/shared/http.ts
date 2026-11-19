type ErrorPayload = {
  code?: string
  message?: string
  request_id?: string
  fields?: Record<string, unknown>
  suggested_service?: string
  confirmation_token?: string
}

export class ApiError extends Error {
  constructor(
    public status: number,
    public payload: ErrorPayload,
  ) {
    super(payload.message || 'Запрос отклонён.')
  }
}

type Options = {
  method?: 'POST' | 'PATCH'
  body?: object
  signal?: AbortSignal
  key?: string
  csrf?: string
}

export async function request<T>(path: string, options: Options = {}): Promise<T> {
  const headers = new Headers({ Accept: 'application/json' })
  if (options.body) headers.set('Content-Type', 'application/json')
  if (options.key) headers.set('Idempotency-Key', options.key)
  if (options.csrf) headers.set('X-CSRFToken', options.csrf)
  const deadline = new AbortController()
  const timer = setTimeout(
    () => deadline.abort(new DOMException('Request timed out', 'TimeoutError')),
    12_000,
  )
  const signal = options.signal ? AbortSignal.any([options.signal, deadline.signal]) : deadline.signal
  try {
    const response = await fetch('/api/v1' + path, {
      method: options.method || 'GET',
      headers,
      body: options.body ? JSON.stringify(options.body) : undefined,
      credentials: 'same-origin',
      cache: 'no-store',
      signal,
    })
    if (response.status === 204) return undefined as T
    const content = await response.json().catch(() => null)
    signal.throwIfAborted()
    if (!response.ok) throw new ApiError(response.status, content || {})
    if (content === null) throw new Error('Пустой ответ сервера.')
    return content as T
  } finally {
    clearTimeout(timer)
  }
}

export async function csrfToken(signal?: AbortSignal): Promise<string> {
  return (await request<{ csrf_token: string }>('/public/session', { signal })).csrf_token
}

export function errorMessage(error: unknown): string {
  if (!(error instanceof ApiError)) return 'Сервер недоступен. Повторите попытку.'
  const fields = Object.values(error.payload.fields ?? {})
    .flat()
    .filter((item): item is string => typeof item === 'string')
  return [error.message, ...fields].join(' ')
}

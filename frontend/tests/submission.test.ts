import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { useResidentForm } from '../src/features/report-submission/model/useResidentForm'
import { useSubmission } from '../src/features/report-submission/model/useSubmission'
import { ref } from 'vue'
import { input, report } from './submission-fixtures'

vi.mock('vue-router', () => ({ useRouter: () => ({ push: vi.fn() }) }))

it('не отправляет заявку с адресом, у которого отсутствуют услуги', async () => {
  const send = vi.fn(async () => Response.json(report))
  vi.stubGlobal('fetch', send)
  const form = useResidentForm(ref(null))
  form.address.value = { id: 101, label: 'Новая, 17', district: 'Северный', services: [] }
  form.description.value = 'Батареи холодные'
  expect(form.valid.value).toBe(false)
  await form.submit()
  expect(send).not.toHaveBeenCalled()
})

beforeEach(() => sessionStorage.clear())
afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

it('повторяет неизменную попытку после таймаута, в том числе после восстановления формы', async () => {
  vi.useFakeTimers()
  let accepted: { key: string | null; body: string } | undefined
  vi.stubGlobal('fetch', async (url: string, request: RequestInit) => {
    if (url.endsWith('/public/session')) return Response.json({ csrf_token: 'csrf' })
    const key = new Headers(request.headers).get('Idempotency-Key')
    const body = String(request.body)
    if (key === null) return Response.json({}, { status: 400 })
    if (accepted) {
      return key === accepted.key && body === accepted.body
        ? Response.json(report)
        : Response.json({}, { status: 409 })
    }
    accepted = { key, body }
    return new Promise<Response>((_, reject) => {
      request.signal?.addEventListener('abort', () => reject(request.signal?.reason), { once: true })
    })
  })

  const first = useSubmission()
  const sending = first.send(input)
  await vi.advanceTimersByTimeAsync(20_000)
  expect(await sending).toBeNull()
  expect(first.uncertain.value).toBe(true)
  expect(first.pending.value?.body).toEqual(input)

  const restored = useSubmission()
  expect(restored.pending.value?.body).toEqual(input)
  expect(await restored.send({ ...input, description: 'Изменившийся текст' })).toBeNull()
  expect(await restored.send(input)).toEqual(report)
  expect(useSubmission().pending.value).toBeNull()
})

it('запрещает повтор невыясненной попытки через 24 часа и начинает новую только явно', async () => {
  vi.useFakeTimers()
  let submissions = 0
  vi.stubGlobal('fetch', async (url: string) => {
    if (url.endsWith('/public/session')) return Response.json({ csrf_token: 'csrf' })
    submissions += 1
    return submissions === 1 ? Response.json({}, { status: 503 }) : Response.json(report)
  })
  const submission = useSubmission()
  expect(await submission.send(input)).toBeNull()
  vi.setSystemTime(Date.now() + 24 * 60 * 60 * 1000)
  expect(await submission.send(input)).toBeNull()
  expect(submissions).toBe(1)
  const oldKey = submission.pending.value?.key
  submission.startNew()
  expect(await submission.send(input)).toEqual(report)
  expect(submissions).toBe(2)
  expect(oldKey).toBeTruthy()
})

it('не восстанавливает попытку отправки другого пользователя', async () => {
  vi.stubGlobal('fetch', async (url: string) =>
    url.endsWith('/public/session')
      ? Response.json({ csrf_token: 'csrf' })
      : Response.json({}, { status: 503 }),
  )
  const first = useSubmission(11)
  await first.send(input)
  expect(first.pending.value).not.toBeNull()
  expect(useSubmission(22).pending.value).toBeNull()
  expect(useSubmission(11).pending.value?.body).toEqual(input)
})

it('проверяет срок повтора после получения CSRF-токена', async () => {
  vi.useFakeTimers()
  let submissions = 0
  let delayToken = false
  vi.stubGlobal('fetch', async (url: string) => {
    if (url.endsWith('/public/session')) {
      if (delayToken) await new Promise((resolve) => setTimeout(resolve, 1000))
      return Response.json({ csrf_token: 'csrf' })
    }
    submissions++
    return submissions === 1 ? Response.json({}, { status: 503 }) : Response.json(report)
  })
  const submission = useSubmission()
  await submission.send(input)
  vi.setSystemTime(Date.now() + 24 * 60 * 60 * 1000 - 500)
  delayToken = true
  const retry = submission.send(input)
  await vi.advanceTimersByTimeAsync(1000)
  expect(await retry).toBeNull()
  expect(submissions).toBe(1)
  expect(submission.expired.value).toBe(true)
  expect(submission.pending.value?.body).toEqual(input)
})

it('сохраняет невыясненную попытку, когда запрос CSRF-токена отклонён', async () => {
  let tokenAvailable = true
  vi.stubGlobal('fetch', async (url: string) => {
    if (url.endsWith('/public/session')) {
      return tokenAvailable ? Response.json({ csrf_token: 'csrf' }) : Response.json({}, { status: 400 })
    }
    return Response.json({}, { status: 503 })
  })
  const submission = useSubmission(11)
  await submission.send(input)
  const attempt = submission.pending.value
  expect(attempt?.key).toBeTruthy()
  tokenAvailable = false
  await submission.send(input)
  expect(submission.uncertain.value).toBe(true)
  expect(useSubmission(11).pending.value).toEqual(attempt)
})

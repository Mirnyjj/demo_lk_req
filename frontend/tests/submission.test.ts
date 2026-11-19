import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { useResidentForm } from '../src/features/report-submission/model/useResidentForm'
import { useSubmission } from '../src/features/report-submission/model/useSubmission'
import { ref } from 'vue'
import type { ReportInput } from '../src/shared/api/public'

const input: ReportInput = {
  building_id: 101,
  description: 'С утра холодные батареи',
  service: 'HOT_WATER',
  service_choice_confirmed: true,
  confirmation_token: 'server-confirmation',
}
const report = {
  public_status: 'RECEIVED',
  message: 'Сообщение принято. Причина уточняется',
  status_url: '/report/opaque-token',
  service: 'HOT_WATER',
  current_work: { kind: 'NONE', work: null },
  planned_work: null,
  completed_work: null,
  has_overdue_start: false,
  processing_delayed: false,
  status_updated_at: '2026-11-18T07:00:00Z',
  evaluated_at: '2026-11-18T07:00:00Z',
}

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

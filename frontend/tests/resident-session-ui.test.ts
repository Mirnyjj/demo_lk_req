import { cleanup, fireEvent, screen, waitFor } from '@testing-library/vue'
import { flushPromises } from '@vue/test-utils'
import { afterEach, expect, it, vi } from 'vitest'
import { profile, visit } from './resident-app-fixtures'

const personalReport = {
  id: 'b65257b0-4e95-460c-8dc5-553854d50ccb',
  address: profile.address!.label,
  service: 'HEATING',
  description: 'Ранее загруженное личное обращение',
  state: 'UNCLUSTERED',
  received_at: '2026-11-26T06:00:00Z',
  status_url: '/report/test-history-link',
}
const history = { count: 1, previous: null, next: null, results: [personalReport] }

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
  window.history.replaceState({}, '', '/')
})

it.each([
  { status: 401, code: 'AUTH_REQUIRED' },
  { status: 403, code: 'RESIDENT_REQUIRED' },
])(
  'закрывает ранее загруженные данные личного кабинета после $code',
  { timeout: 10_000 },
  async ({ status, code }) => {
    let historyAllowed = true
    vi.stubGlobal('fetch', async (path: string) => {
      if (path.endsWith('/resident/session')) return Response.json(profile)
      if (path.includes('/resident/reports?'))
        return historyAllowed ? Response.json(history) : Response.json({ code }, { status })
      return Response.json({}, { status: 404 })
    })
    const router = await visit('/account')
    await screen.findByText(personalReport.description)
    historyAllowed = false
    await fireEvent.click(screen.getByRole('button', { name: 'Обновить историю' }))
    await waitFor(() => expect(router.currentRoute.value.path).toBe('/login'))
    expect(screen.queryByText(personalReport.description)).toBeNull()
    expect(screen.queryByText(profile.full_name)).toBeNull()
  },
)

it('покидает личный кабинет при выходе из уже истёкшей сессии', async () => {
  vi.stubGlobal('fetch', async (path: string) => {
    if (path.endsWith('/resident/session')) return Response.json(profile)
    if (path.endsWith('/public/session')) return Response.json({ csrf_token: 'test-token' })
    if (path.endsWith('/resident/logout')) return Response.json({ code: 'AUTH_REQUIRED' }, { status: 401 })
    if (path.includes('/resident/reports?')) return Response.json(history)
    return Response.json({}, { status: 404 })
  })
  const router = await visit('/account')
  await fireEvent.click(await screen.findByRole('button', { name: 'Выйти из кабинета' }))
  await waitFor(() => expect(router.currentRoute.value.path).toBe('/login'))
  expect(screen.queryByText(profile.full_name)).toBeNull()
})

it('игнорирует позднее сохранение профиля после выхода из кабинета', async () => {
  let completeSave: ((response: Response) => void) | undefined
  vi.stubGlobal('fetch', async (path: string, options: RequestInit) => {
    if (path.endsWith('/resident/profile') && options.method === 'PATCH')
      return new Promise<Response>((resolve) => (completeSave = resolve))
    if (path.endsWith('/resident/session')) return Response.json(profile)
    if (path.endsWith('/public/session')) return Response.json({ csrf_token: 'test-token' })
    if (path.endsWith('/resident/logout')) return new Response(null, { status: 204 })
    if (path.includes('/resident/reports?')) return Response.json(history)
    return Response.json({}, { status: 404 })
  })
  const router = await visit('/account')
  await fireEvent.click(await screen.findByRole('button', { name: 'Адрес и услуги' }))
  await fireEvent.update(screen.getByRole('textbox', { name: 'ФИО' }), 'Изменённое имя')
  await fireEvent.click(screen.getByRole('button', { name: 'Сохранить профиль' }))
  await waitFor(() => expect(completeSave).toBeTypeOf('function'))
  await fireEvent.click(screen.getByRole('button', { name: 'Выйти из кабинета' }))
  await waitFor(() => expect(router.currentRoute.value.path).toBe('/login'))

  completeSave!(Response.json({ ...profile, full_name: 'Изменённое имя' }))
  await flushPromises()
  expect(screen.queryByRole('link', { name: 'Личный кабинет' })).toBeNull()
  expect(screen.getByRole('link', { name: 'Диспетчерская' })).toBeTruthy()
})

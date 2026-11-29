import { cleanup, fireEvent, screen, waitFor, within } from '@testing-library/vue'
import { afterEach, expect, it, vi } from 'vitest'
import { report } from './submission-fixtures'
import { profile, visit } from './resident-app-fixtures'

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
  window.history.replaceState({}, '', '/')
})

it('открывает старую ссылку, разрешённую сервером для исходной cookie без входа', async () => {
  const status = {
    ...report,
    message: 'Статус сохранённого обращения',
    status_url: '/report/legacy-token',
  }
  const fetch = vi.fn(async (path: string, request: RequestInit) => {
    if (path.endsWith('/resident/session')) return new Response(null, { status: 204 })
    if (path.endsWith('/public/reports/legacy-token/status') && request.credentials === 'same-origin')
      return Response.json(status)
    return Response.json({}, { status: 404 })
  })
  vi.stubGlobal('fetch', fetch)
  const router = await visit(status.status_url)
  expect(router.currentRoute.value.path).toBe(status.status_url)
  await screen.findByRole('heading', { name: status.message })
})

it('предлагает вход с возвратом к ссылке, если гость не может прочитать статус', async () => {
  vi.stubGlobal('fetch', async (path: string) =>
    path.endsWith('/resident/session')
      ? new Response(null, { status: 204 })
      : Response.json({}, { status: 404 }),
  )
  const router = await visit('/report/private-token')
  const loginPath = '/login?next=/report/private-token'
  await waitFor(() => {
    expect(screen.getAllByRole('link').some((link) => link.getAttribute('href') === loginPath)).toBe(true)
  })
  expect(router.currentRoute.value.path).toBe('/report/private-token')
  expect(screen.queryByRole('button', { name: 'Скопировать ссылку' })).toBeNull()
})

it('не предлагает замену услугой дома, которой нет в профиле жителя', async () => {
  vi.stubGlobal('fetch', async (path: string) => {
    if (path.endsWith('/resident/session')) return Response.json(profile)
    if (path.endsWith('/public/session')) return Response.json({ csrf_token: 'csrf' })
    if (path.endsWith('/public/reports')) {
      return Response.json(
        {
          code: 'SERVICE_CONFIRMATION_REQUIRED',
          suggested_service: 'HOT_WATER',
          confirmation_token: 'signed-token',
        },
        { status: 400 },
      )
    }
    return Response.json({}, { status: 404 })
  })
  await visit('/')
  await fireEvent.update(await screen.findByRole('textbox', { name: 'Что случилось?' }), 'Нет горячей воды')
  await fireEvent.click(screen.getByRole('button', { name: 'Отправить сообщение' }))
  await screen.findByRole('group', { name: 'Подтверждение услуги' })
  expect(screen.queryByRole('button', { name: 'Выбрать предложенную' })).toBeNull()
  expect(screen.getByRole<HTMLButtonElement>('button', { name: /Подтвердить/ }).disabled).toBe(false)
})

it('объясняет в кабинете, что у адреса без услуг пока недоступны обращения', async () => {
  const unserved = {
    ...profile,
    address: { ...profile.address, services: [] },
    services: [],
    available_services: [],
  }
  vi.stubGlobal('fetch', async (path: string) =>
    path.endsWith('/resident/session')
      ? Response.json(unserved)
      : Response.json({ count: 0, previous: null, next: null, results: [] }),
  )
  await visit('/account')
  const address = (await screen.findByRole('heading', { name: 'Мой дом' })).closest('section')!
  expect(within(address).getByRole('status')).toBeTruthy()
  expect(screen.getByRole('link', { name: 'Новое обращение' })).toBeTruthy()
})

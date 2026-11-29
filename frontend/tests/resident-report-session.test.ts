import { cleanup, fireEvent, screen, waitFor } from '@testing-library/vue'
import { afterEach, expect, it, vi } from 'vitest'
import { profile, visit } from './resident-app-fixtures'
import { report } from './submission-fixtures'

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
  window.history.replaceState({}, '', '/')
  sessionStorage.clear()
})

it.each([
  { stage: 'post', status: 401, code: 'AUTH_REQUIRED' },
  { stage: 'post', status: 403, code: 'RESIDENT_REQUIRED' },
  { stage: 'csrf', status: 401, code: 'AUTH_REQUIRED' },
])('после $stage/$code позволяет войти и повторить ту же отправку', { timeout: 10_000 }, async (scenario) => {
  let signedIn = true
  const attempts: { key: string | null; body: unknown }[] = []
  const denied = () => Response.json({ code: scenario.code }, { status: scenario.status })
  const result = { ...report, service: 'HEATING' }
  vi.stubGlobal('fetch', async (path: string, options: RequestInit) => {
    if (path.endsWith('/resident/session'))
      return signedIn ? Response.json(profile) : new Response(null, { status: 204 })
    if (path.endsWith('/resident/login')) {
      signedIn = true
      return Response.json(profile)
    }
    if (path.endsWith('/public/session')) {
      if (!signedIn && scenario.stage === 'csrf') return denied()
      return Response.json({ csrf_token: 'synthetic-token' })
    }
    if (path.includes('/public/buildings/')) return Response.json(result)
    if (path.endsWith('/public/reports/opaque-token/status')) return Response.json(result)
    if (path.endsWith('/public/reports')) {
      attempts.push({
        key: new Headers(options.headers).get('Idempotency-Key'),
        body: JSON.parse(String(options.body)),
      })
      if (!signedIn) return denied()
      if (scenario.stage === 'csrf' && attempts.length === 1) return Response.json({}, { status: 503 })
      return Response.json(result)
    }
    return Response.json({}, { status: 404 })
  })
  const router = await visit('/')
  const description = 'Радиаторы остаются холодными'
  await fireEvent.update(await screen.findByRole('textbox', { name: 'Что случилось?' }), description)
  if (scenario.stage === 'csrf') {
    await fireEvent.click(screen.getByRole('button', { name: 'Отправить сообщение' }))
    await screen.findByRole('button', { name: 'Повторить отправку' })
    signedIn = false
    await fireEvent.click(screen.getByRole('button', { name: 'Повторить отправку' }))
  } else {
    signedIn = false
    await fireEvent.click(screen.getByRole('button', { name: 'Отправить сообщение' }))
  }
  await screen.findByRole('button', { name: 'Войти' }, { timeout: 4000 })
  expect(router.currentRoute.value.query.next).toBe('/')
  expect(screen.queryByRole('link', { name: 'Личный кабинет' })).toBeNull()
  expect(attempts).toHaveLength(1)

  signedIn = true
  await fireEvent.update(screen.getByLabelText('Логин'), profile.username)
  await fireEvent.update(screen.getByLabelText('Пароль'), 'synthetic-password')
  await fireEvent.click(screen.getByRole('button', { name: 'Войти' }))
  const retry = await screen.findByRole('button', { name: 'Повторить отправку' })
  expect(screen.getByRole('textbox', { name: 'Что случилось?' })).toHaveProperty('value', description)
  await fireEvent.click(retry)
  await waitFor(() => expect(router.currentRoute.value.path).toBe(result.status_url))
  expect(attempts).toHaveLength(2)
  expect(attempts[0].key).toBeTruthy()
  expect(attempts[1]).toEqual(attempts[0])
})

it.each([
  { path: '/account', status: 401, code: 'AUTH_REQUIRED' },
  { path: '/', status: 403, code: 'RESIDENT_REQUIRED' },
])('завершает сеанс после $code при проверке работ на $path', async ({ path, status, code }) => {
  vi.stubGlobal('fetch', async (url: string) => {
    if (url.endsWith('/resident/session')) return Response.json(profile)
    if (url.includes('/public/buildings/')) return Response.json({ code }, { status })
    return Response.json({ count: 0, previous: null, next: null, results: [] })
  })
  const router = await visit(path)
  await waitFor(() => expect(router.currentRoute.value.path).toBe('/login'))
  expect(screen.queryByText(profile.address!.label)).toBeNull()
})

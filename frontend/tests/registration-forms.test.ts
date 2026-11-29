import { cleanup, fireEvent, screen, waitFor } from '@testing-library/vue'
import { afterEach, expect, it, vi } from 'vitest'
import { profile, visit } from './resident-app-fixtures'

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
  window.history.replaceState({}, '', '/')
})

async function openRegistration() {
  await visit('/login')
  await fireEvent.click(screen.getByRole('button', { name: 'Регистрация' }))
  return screen.getByRole('combobox', { name: 'Адрес дома' })
}

it('даёт контакт, когда дома нет в локальном справочнике, и сохраняет набранный адрес', async () => {
  vi.stubGlobal('fetch', async (url: string) => {
    if (url.includes('/public/addresses?') && !url.includes('include_external')) return Response.json([])
    return Response.json({}, { status: 503 })
  })
  const address = await openRegistration()
  await fireEvent.update(address, 'Отсутствующая улица, 6')
  const support = await screen.findByRole('link', { name: 'Тепловая справочная служба' })
  expect(support.getAttribute('href')).toBe('https://tss.tplusgroup.ru/')
  expect(address).toHaveProperty('value', 'Отсутствующая улица, 6')
  expect(screen.getByRole('button', { name: 'Создать личный кабинет' })).toHaveProperty('disabled', true)
})

it('разрешает регистрацию по справочнику только после отдельного согласия', async () => {
  const submissions: unknown[] = []
  vi.stubGlobal('fetch', async (url: string, options: RequestInit) => {
    if (url.includes('/public/addresses?')) return Response.json([profile.address])
    if (url.endsWith('/public/session')) return Response.json({ csrf_token: 'csrf' })
    if (url.endsWith('/resident/register')) {
      submissions.push(JSON.parse(String(options.body)))
      return Response.json(profile, { status: 201 })
    }
    if (url.endsWith('/resident/session')) return Response.json(profile)
    return Response.json({ results: [] })
  })
  const address = await openRegistration()
  await fireEvent.update(address, 'Солнечная')
  await fireEvent.click(await screen.findByRole('option', { name: /Солнечная/ }))
  await fireEvent.update(screen.getByLabelText('ФИО'), profile.full_name)
  await fireEvent.update(screen.getByLabelText('Email'), profile.email)
  await fireEvent.update(screen.getByLabelText('Логин'), profile.username)
  await fireEvent.update(screen.getByLabelText('Пароль'), 'test-password')
  const submit = screen.getByRole('button', { name: 'Создать личный кабинет' })
  expect(submit).toHaveProperty('disabled', true)
  const consent = screen.getByRole('checkbox', { name: 'Даю согласие на обработку персональных данных' })
  expect(consent).toHaveProperty('checked', false)
  expect(screen.getByRole('link', { name: 'Текст согласия' }).getAttribute('href')).toBe('/consent')
  await fireEvent.click(consent)
  await fireEvent.click(submit)
  await waitFor(() =>
    expect(submissions).toEqual([expect.objectContaining({ consent_version: 'demo-2026-11-28' })]),
  )
})

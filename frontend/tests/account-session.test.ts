import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { useResidentAccount } from '../src/features/account/useResidentAccount'

const profile = {
  id: 7,
  username: 'resident',
  full_name: 'Иван Петров',
  email: 'ivan@example.test',
  account_number: '000000000007',
  services: ['HEATING'],
  available_services: ['HEATING'],
  address: { id: 1, label: 'Теплогород, Тепловая, 1', district: 'Северный', services: ['HEATING'] },
}

beforeEach(() => setActivePinia(createPinia()))
afterEach(() => vi.unstubAllGlobals())

it('восстанавливает профиль вошедшего жителя, а выход очищает личные данные', async () => {
  let signedIn = true
  vi.stubGlobal('fetch', async (url: string, options: RequestInit) => {
    if (url.endsWith('/public/session')) return Response.json({ csrf_token: 'csrf' })
    if (url.endsWith('/resident/logout') && options.method === 'POST') {
      signedIn = false
      return new Response(null, { status: 204 })
    }
    return signedIn ? Response.json(profile) : Response.json({ code: 'AUTH_REQUIRED' }, { status: 401 })
  })
  const account = useResidentAccount()
  await account.check()
  expect(account.profile?.account_number).toBe('000000000007')
  await account.signOut()
  expect(account.profile).toBeNull()
  await account.check()
  expect(account.profile).toBeNull()
})

it('не сохраняет профиль при отказе авторизации', async () => {
  vi.stubGlobal('fetch', async (url: string) =>
    url.endsWith('/public/session')
      ? Response.json({ csrf_token: 'csrf' })
      : Response.json({ code: 'BAD_CREDENTIALS' }, { status: 401 }),
  )
  const account = useResidentAccount()
  expect(await account.signIn('resident', 'wrong')).toBe(false)
  expect(account.profile).toBeNull()
  expect(account.error).not.toBe('')
})

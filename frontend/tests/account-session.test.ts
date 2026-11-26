import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { useStaff } from '../src/entities/session/model/useStaff'
import { useResidentAccount } from '../src/entities/session/model/useResidentAccount'
import { ApiError, type ResidentProfile } from '../src/shared/api'

const profile: ResidentProfile = {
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

it.each(['login', 'logout'])('очищает профиль жителя при %s в диспетчерской', async (operation) => {
  const staff = { id: 2, username: 'dispatcher', name: 'Диспетчер', role: 'DISPATCHER' as const }
  vi.stubGlobal('fetch', async (url: string) => {
    if (url.endsWith('/public/session')) return Response.json({ csrf_token: 'csrf' })
    if (url.endsWith('/session/login')) return Response.json(staff)
    if (url.endsWith('/session/logout')) return new Response(null, { status: 204 })
    return Response.json({}, { status: 404 })
  })
  const account = useResidentAccount()
  account.profile = { ...profile, services: ['HEATING'], available_services: ['HEATING'], address: null }
  const session = useStaff()
  session.staff = staff
  if (operation === 'login') await session.signIn('dispatcher', 'test-password')
  else await session.signOut()
  expect(account.profile).toBeNull()
})

it('закрывает рабочую панель при отзыве роли и сохраняет её при ошибке CSRF', () => {
  const session = useStaff()
  const staff = { id: 2, username: 'dispatcher', name: 'Диспетчер', role: 'DISPATCHER' as const }
  session.staff = staff
  session.handleError(new ApiError(403, { code: 'CSRF_FAILED' }))
  expect(session.staff).toEqual(staff)
  expect(session.authRequired).toBe(false)

  session.handleError(new ApiError(403, { code: 'FORBIDDEN' }))
  expect(session.staff).toBeNull()
  expect(session.authRequired).toBe(true)
})

it.each(['выход жителя', 'вход другого жителя', 'вход сотрудника'])(
  'не принимает ответ проверки прежней сессии после операции «%s»',
  async (operation) => {
    const otherProfile = { ...profile, id: 8, account_number: '000000000008', username: 'other' }
    let resolveCheck: ((value: Response) => void) | undefined
    vi.stubGlobal('fetch', async (url: string) => {
      if (url.endsWith('/resident/profile'))
        return new Promise<Response>((resolve) => (resolveCheck = resolve))
      if (url.endsWith('/public/session')) return Response.json({ csrf_token: 'csrf' })
      if (url.endsWith('/resident/login')) return Response.json(otherProfile)
      if (url.endsWith('/resident/logout')) return new Response(null, { status: 204 })
      if (url.endsWith('/session/login'))
        return Response.json({ id: 2, username: 'dispatcher', name: 'Диспетчер', role: 'DISPATCHER' })
      return Response.json({}, { status: 404 })
    })
    const account = useResidentAccount()
    account.profile = profile
    const checking = account.check()
    await vi.waitFor(() => expect(resolveCheck).toBeTypeOf('function'))

    const isResident = operation === 'вход другого жителя'
    if (operation === 'выход жителя') await account.signOut()
    else if (isResident) await account.signIn(otherProfile.username, 'test-password')
    else await useStaff().signIn('dispatcher', 'test-password')

    resolveCheck!(
      isResident ? Response.json({ code: 'AUTH_REQUIRED' }, { status: 401 }) : Response.json(profile),
    )
    expect(await checking).toBe(isResident)
    expect(account.profile).toEqual(isResident ? otherProfile : null)
  },
)

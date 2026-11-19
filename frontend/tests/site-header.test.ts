import { cleanup, render, within } from '@testing-library/vue'
import { createPinia } from 'pinia'
import { afterEach, expect, it, vi } from 'vitest'
import { nextTick } from 'vue'
import { createMemoryHistory, createRouter } from 'vue-router'
import { useResidentAccount } from '@/entities/session'
import { SiteHeader } from '@/widgets/site-header'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

it('скрывает переход в диспетчерскую после входа жителя и возвращает его после выхода', async () => {
  vi.stubGlobal('fetch', async (url: string, request: RequestInit) => {
    if (url.endsWith('/public/session')) return Response.json({ csrf_token: 'csrf' })
    if (url.endsWith('/resident/login') && request.method === 'POST') {
      return Response.json({
        id: 7,
        username: 'resident',
        full_name: 'Иван Петров',
        email: 'ivan@example.test',
        account_number: '000000000007',
        services: ['HEATING'],
        available_services: ['HEATING'],
        address: null,
      })
    }
    if (url.endsWith('/resident/logout') && request.method === 'POST') {
      return new Response(null, { status: 204 })
    }
    return Response.json({}, { status: 404 })
  })
  const pinia = createPinia()
  const router = createRouter({
    history: createMemoryHistory(),
    routes: ['/', '/login', '/account', '/dispatch'].map((path) => ({
      path,
      component: { render: () => null },
    })),
  })
  await router.push('/')
  const header = render(SiteHeader, { global: { plugins: [pinia, router] } })
  const dispatchLink = () =>
    header.getAllByRole('link').find((link) => link.getAttribute('href') === '/dispatch')
  const account = useResidentAccount(pinia)

  expect(dispatchLink()).toBeDefined()

  expect(await account.signIn('resident', 'test-password')).toBe(true)
  await nextTick()
  expect(dispatchLink()).toBeUndefined()
  const navigation = within(header.getByRole('navigation'))
  expect(navigation.getAllByRole('link').map((link) => link.getAttribute('href'))).toEqual(['/account'])
  expect(header.container.querySelector('a.brand')?.getAttribute('href')).toBe('/account')

  expect(await account.signOut()).toBe(true)
  await nextTick()
  expect(dispatchLink()).toBeDefined()
})

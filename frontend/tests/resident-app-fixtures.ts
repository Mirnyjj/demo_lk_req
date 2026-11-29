import { render } from '@testing-library/vue'
import { createPinia } from 'pinia'
import { vi } from 'vitest'
import App from '../src/app/App.vue'
import { createAppRouter } from '../src/app/providers/router'
import type { ResidentProfile } from '../src/shared/api'

export const profile: ResidentProfile = {
  id: 1,
  username: 'resident',
  full_name: 'Пётр Петров',
  email: 'test@example.test',
  account_number: '000000000001',
  address: { id: 1, label: 'Солнечная, 1', district: 'Северный', services: ['HEATING', 'HOT_WATER'] },
  services: ['HEATING'],
  available_services: ['HEATING', 'HOT_WATER'],
}

export async function visit(path: string) {
  vi.spyOn(window, 'scrollTo').mockImplementation(() => {})
  window.history.replaceState({}, '', path)
  const pinia = createPinia()
  const router = createAppRouter(pinia)
  render(App, { global: { plugins: [pinia, router] } })
  await router.isReady()
  return router
}

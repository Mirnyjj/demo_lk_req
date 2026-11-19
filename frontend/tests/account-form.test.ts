import { ref } from 'vue'
import { afterEach, expect, it, vi } from 'vitest'
import { useResidentForm } from '../src/features/report-submission/model/useResidentForm'
import type { ResidentProfile } from '../src/shared/api/account'
import type { Service } from '../src/shared/api/public'

vi.mock('vue-router', () => ({ useRouter: () => ({ push: vi.fn() }) }))
afterEach(() => {
  vi.unstubAllGlobals()
  sessionStorage.clear()
})

it('предлагает только услуги профиля и блокирует подмену адреса или услуги', async () => {
  const profile = ref<ResidentProfile | null>({
    id: 1,
    username: 'ivan',
    full_name: 'Иван',
    email: 'ivan@example.test',
    account_number: '100001',
    services: ['COLD_WATER'],
    available_services: ['HEATING', 'COLD_WATER'],
    address: { id: 8, label: 'Солнечная, 10', district: 'Северный', services: ['HEATING', 'COLD_WATER'] },
  })
  const form = useResidentForm(profile)
  form.description.value = 'Нет холодной воды'
  expect(form.serviceOptions.value).toEqual(['COLD_WATER'])
  expect(form.service.value).toBe('COLD_WATER')
  expect(form.valid.value).toBe(true)
  form.service.value = 'HEATING' as Service
  expect(form.valid.value).toBe(false)
  form.service.value = 'COLD_WATER'
  form.address.value = { ...profile.value!.address!, id: 999 }
  expect(form.valid.value).toBe(false)
})

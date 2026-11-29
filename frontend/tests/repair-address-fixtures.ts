import { fireEvent, render, screen, waitFor } from '@testing-library/vue'
import { flushPromises } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { expect, vi } from 'vitest'
import RepairEditor from '../src/features/dispatch-actions/ui/RepairEditor.vue'
import type { Address, Repair } from '../src/shared/api'

export const houses: Address[] = [
  { id: 1, label: 'Самара, Солнечная, 1', district: 'Северный', services: ['HEATING', 'HOT_WATER'] },
  { id: 2, label: 'Самара, Еловая, 2', district: 'Северный', services: ['HEATING'] },
  { id: 3, label: 'Самара, Новая, 3', district: 'Северный', services: ['POWER'] },
]
export const repair: Repair = {
  id: '9a27f53d-9d93-4c7d-adeb-eb851654f895',
  version: 1,
  service: 'HEATING',
  type: 'PLANNED',
  status: 'DRAFT',
  description: 'Проверка отопления',
  source: 'Диспетчер',
  building_ids: [1],
  buildings: [houses[0]],
  planned_start: null,
  eta: null,
  actual_completed_at: null,
  processed_version: 1,
  processing_failed_version: null,
  processing_attempts: 0,
  updated_at: '2026-11-19T10:00:00Z',
}

export function editor(value: Repair | null) {
  const writes: object[] = []
  vi.stubGlobal('fetch', async (path: string, request: RequestInit) => {
    const url = new URL(path, 'http://localhost')
    if (url.pathname.endsWith('/public/session')) return Response.json({ csrf_token: 'csrf' })
    if (url.pathname.endsWith('/public/addresses')) {
      const query = url.searchParams.get('q') || ''
      return Response.json(houses.filter(({ label }) => label.includes(query)))
    }
    if (url.pathname.includes('/dispatch/repairs') && ['POST', 'PATCH'].includes(request.method || '')) {
      const payload = JSON.parse(String(request.body))
      writes.push(payload)
      return Response.json({
        ...repair,
        ...payload,
        version: (value?.version || 0) + 1,
        buildings: houses.filter((house) => payload.building_ids.includes(house.id)),
      })
    }
    throw new Error('Unexpected API: ' + path)
  })
  return {
    view: render(RepairEditor, { props: { repair: value }, global: { plugins: [createPinia()] } }),
    writes,
  }
}

export async function chooseHouse(street: string) {
  await fireEvent.update(screen.getByRole('combobox', { name: 'Добавить дом' }), street)
  await fireEvent.click(await screen.findByRole('option'))
}

export async function openSelect(field: string) {
  await fireEvent.keyDown(screen.getByRole('combobox', { name: field }), { key: 'Enter' })
}

export async function chooseOption(field: string, name: string) {
  await openSelect(field)
  await fireEvent.keyDown(await screen.findByRole('option', { name }), { key: 'Enter' })
  await waitFor(() => expect(screen.queryByRole('listbox')).toBeNull())
}

export const chooseStatus = (name: string) => chooseOption('Статус', name)

export async function save() {
  await fireEvent.submit(
    screen.getByRole('button', { name: /Создать черновик|Сохранить изменения/ }).closest('form')!,
  )
  await flushPromises()
}

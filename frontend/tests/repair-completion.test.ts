import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/vue'
import { createPinia } from 'pinia'
import { afterEach, expect, it, vi } from 'vitest'
import RepairEditor from '../src/features/dispatch-actions/ui/RepairEditor.vue'
import type { Repair } from '../src/shared/api/contracts/dispatch'

const active = {
  id: 'a410a6f2-2610-464e-bff8-4963f9ec9234',
  version: 2,
  status: 'ACTIVE',
  service: 'HEATING',
  type: 'PLANNED',
  description: 'Замена задвижки',
  source: 'Бригада',
  building_ids: [1],
  buildings: [{ id: 1, label: 'Солнечная, 1', services: ['HEATING'] }],
  planned_start: '2026-11-19T11:30:26+04:00',
  eta: null,
  actual_completed_at: null,
  activated_at: '2026-11-19T14:05:12.091153+04:00',
  updated_at: '2026-11-19T14:05:12.091153+04:00',
  processing_attempts: 0,
  processed_version: 2,
  processing_failed_version: null,
} satisfies Repair & { activated_at: string }

afterEach(() => {
  cleanup()
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

function renderActiveEditor() {
  vi.stubGlobal('fetch', async (url: string, request: RequestInit) => {
    if (url.endsWith('/public/session')) return Response.json({ csrf_token: 'csrf' })
    if (!url.endsWith(`/dispatch/repairs/${active.id}`) || request.method !== 'PATCH') {
      return Response.json({}, { status: 404 })
    }
    const { status, version, actual_completed_at } = JSON.parse(String(request.body))
    if (version !== active.version) return Response.json({ code: 'VERSION_CONFLICT' }, { status: 409 })
    const validCompletion =
      status === 'COMPLETED'
        ? Date.parse(actual_completed_at) >= Date.parse(active.activated_at)
        : actual_completed_at === null
    if (!validCompletion) {
      return Response.json({ code: 'INVALID_COMPLETION_TIME' }, { status: 400 })
    }
    return Response.json({ ...active, status, version: version + 1, actual_completed_at })
  })

  return render(RepairEditor, { props: { repair: active }, global: { plugins: [createPinia()] } })
}

async function selectStatus(name: string) {
  await fireEvent.keyDown(screen.getByRole('combobox', { name: 'Статус' }), { key: 'Enter' })
  await fireEvent.keyDown(await screen.findByRole('option', { name }), { key: 'Enter' })
  await waitFor(() => expect(screen.queryByRole('listbox')).toBeNull())
}

it('заполняет время при выборе завершения и сохраняет его без ручного ввода', async () => {
  vi.setSystemTime(new Date('2026-11-19T10:05:31.234Z'))
  const editor = renderActiveEditor()
  await fireEvent.click(screen.getByRole('button', { name: /Изменить/ }))
  await selectStatus('Завершён')
  const completion = screen.getByLabelText(/Фактическое завершение/)
  expect(completion).toHaveProperty('value', '2026-11-19T14:05:31.234')

  await fireEvent.submit(screen.getByRole('button', { name: 'Сохранить изменения' }).closest('form')!)
  await waitFor(() => expect(editor.emitted('saved') ?? []).toHaveLength(1))
  const [saved] = editor.emitted<Repair[]>('saved')[0]!
  expect(saved).toMatchObject({ status: 'COMPLETED', version: 3 })
  expect(new Date(saved!.actual_completed_at!).toISOString()).toBe('2026-11-19T10:05:31.234Z')
})

it.each([
  ['COMPLETED', '2026-11-19T14:05:31', '2026-11-19T10:05:31.000Z'],
  ['COMPLETED', '2026-11-19T14:05:31.234', '2026-11-19T10:05:31.234Z'],
  ['CANCELLED', '2026-11-19T14:05:31', null],
])('сохраняет статус %s после ввода времени завершения %s', async (status, input, expected) => {
  vi.setSystemTime(new Date('2026-11-19T10:05:44.123Z'))
  const editor = renderActiveEditor()
  await fireEvent.click(screen.getByRole('button', { name: /Изменить/ }))
  await selectStatus('Завершён')
  await fireEvent.update(screen.getByLabelText(/Фактическое завершение/), input)
  if (status === 'COMPLETED') await selectStatus('Активен')
  await selectStatus(status === 'COMPLETED' ? 'Завершён' : 'Отменён')
  await fireEvent.submit(screen.getByRole('button', { name: 'Сохранить изменения' }).closest('form')!)

  await waitFor(() => expect(editor.emitted('saved') ?? []).toHaveLength(1))
  const [saved] = editor.emitted<Repair[]>('saved')[0]!
  expect(saved).toMatchObject({ status, version: 3 })
  expect(saved?.actual_completed_at ? new Date(saved.actual_completed_at).toISOString() : null).toBe(expected)
})

import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/vue'
import { flushPromises } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { afterEach, expect, it, vi } from 'vitest'
import IncidentOperations from '../src/features/dispatch-actions/ui/IncidentOperations.vue'
import ReportActions from '../src/features/dispatch-actions/ui/ReportActions.vue'
import type { Incident, Report } from '../src/shared/api'

const time = '2026-11-19T10:00:00Z'
const incident: Incident = {
  id: 'incident-1',
  version: 1,
  building_id: 1,
  building: 'Солнечная, 1',
  district: 'Северный',
  service: 'HEATING',
  state: 'INVESTIGATING',
  assignee: null,
  first_received_at: time,
  last_received_at: time,
  created_at: time,
  window_evaluated_at: time,
  current_auto_priority: 'P3',
  current_auto_reasons: [],
  peak_auto_priority: 'P3',
  peak_auto_reasons: [],
  peak_auto_at: null,
  manual_priority: null,
  manual_priority_reason: null,
  effective_priority: 'P3',
  vote_count: 0,
  vote_building_ids: [],
  active_buildings: [],
  historical_buildings: [],
  needs_review: false,
  review_reasons: [],
  linked_repair_id: null,
  last_linked_repair_id: null,
  repair_coverage_issues: [],
  target_id: null,
}
const report: Report = {
  id: 'report-1',
  version: 1,
  building_id: 1,
  address: 'Солнечная, 1',
  description: 'С утра холодно',
  explicit_service: 'HEATING',
  service: 'HEATING',
  symptom: 'UNKNOWN',
  classification_source: null,
  classifier_version: null,
  service_choice_confirmed: false,
  service_mismatch: false,
  state: 'NEEDS_REVIEW',
  processing_reason: null,
  matched_repair_id: null,
  completed_repair_id: null,
  incident_id: null,
  received_at: time,
  processing_requested_at: time,
  updated_at: time,
  processing_revision: 1,
  processed_revision: null,
  failed_revision: null,
  processing_attempts: 0,
  cluster_excluded_reason: null,
}

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

it.each([
  {
    entity: 'incident',
    action: 'Закрыть инцидент',
    save: 'Подтвердить',
  },
  {
    entity: 'report',
    action: 'Классифицировать',
    save: 'Сохранить решение',
  },
])('сохраняет поля формы $entity и блокирует устаревшее решение', async (scenario) => {
  const writes: { version: number; reason: string }[] = []
  const record = scenario.entity === 'report' ? report : incident
  vi.stubGlobal('fetch', async (url: string, options: RequestInit) => {
    if (url.endsWith('/public/session')) return Response.json({ csrf_token: 'test-token' })
    writes.push(JSON.parse(String(options.body)))
    return Response.json({ ...record, version: 3 })
  })
  const global = { plugins: [createPinia()] }
  const view =
    scenario.entity === 'report'
      ? render(ReportActions, { props: { report }, global })
      : render(IncidentOperations, { props: { incident }, global })
  const open = () => fireEvent.click(screen.getByRole('button', { name: scenario.action }))
  const submit = () => screen.getByRole<HTMLButtonElement>('button', { name: scenario.save })
  const reason = () => screen.getByRole<HTMLTextAreaElement>('textbox', { name: 'Причина' })

  await open()
  await fireEvent.update(reason(), 'Проверено до обновления')
  await view.rerender({ [scenario.entity]: { ...record, version: 2 } })
  expect(reason().value).toBe('Проверено до обновления')
  await fireEvent.submit(submit().form!)
  await flushPromises()
  expect(writes).toEqual([])
  expect(submit().disabled).toBe(true)

  await fireEvent.click(screen.getByRole('button', { name: 'Отмена' }))
  await open()
  await fireEvent.update(reason(), 'Проверено после обновления')
  await fireEvent.click(submit())
  await waitFor(() =>
    expect(writes).toEqual([
      {
        version: 2,
        reason: 'Проверено после обновления',
        ...(scenario.entity === 'report' ? { service: 'HEATING' } : {}),
      },
    ]),
  )
})

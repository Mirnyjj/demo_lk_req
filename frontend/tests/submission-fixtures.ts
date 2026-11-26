import type { ReportInput, ReportStatus } from '../src/shared/api'

export const input: ReportInput = {
  building_id: 101,
  description: 'С утра холодные батареи',
  service: 'HOT_WATER',
  service_choice_confirmed: true,
  confirmation_token: 'server-confirmation',
}

export const report: ReportStatus = {
  public_status: 'RECEIVED',
  message: 'Сообщение принято. Причина уточняется',
  status_url: '/report/opaque-token',
  service: 'HOT_WATER',
  current_work: { kind: 'NONE', work: null },
  planned_work: null,
  completed_work: null,
  has_overdue_start: false,
  processing_delayed: false,
  status_updated_at: '2026-11-18T07:00:00Z',
  evaluated_at: '2026-11-18T07:00:00Z',
}

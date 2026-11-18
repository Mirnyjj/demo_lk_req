import { request } from './http'

export type Service = 'HEATING' | 'HOT_WATER'
export type Address = {
  id: number
  label: string
  district: string
  services: Service[]
}

type Work = {
  service: Service
  type: 'PLANNED' | 'EMERGENCY'
  status: string
  description: string
  planned_start: string | null
  eta: string | null
  actual_completed_at: string | null
  updated_at: string
}

export type BuildingStatus = {
  service: Service | null
  current_work: { kind: 'NONE' | 'SINGLE' | 'MULTIPLE'; work: Work | null }
  planned_work: Work | null
  has_overdue_start: boolean
  evaluated_at: string
}

export type ReportStatus = BuildingStatus & {
  public_status: string
  message: string
  status_url: string
  completed_work: Work | null
  processing_delayed: boolean
  status_updated_at: string
}

export type ReportInput = {
  building_id: number
  description: string
  service: Service | null
  service_choice_confirmed: boolean
  confirmation_token: string | null
}

export const findAddresses = (query: string, signal: AbortSignal) =>
  request<Address[]>('/public/addresses?' + new URLSearchParams({ q: query }), {
    signal,
  })

export const getBuildingStatus = (id: number, service: Service, signal: AbortSignal) =>
  request<BuildingStatus>(`/public/buildings/${id}/status?service=${service}`, {
    signal,
  })

export const getReportStatus = (token: string, signal: AbortSignal) =>
  request<ReportStatus>(`/public/reports/${encodeURIComponent(token)}/status`, {
    signal,
  })

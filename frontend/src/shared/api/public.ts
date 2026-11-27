import { csrfToken, request } from './http'

export type Service = 'HEATING' | 'HOT_WATER' | 'POWER' | 'COLD_WATER' | 'WASTEWATER'
export type Address = {
  city?: string
  street?: string
  number?: string
  block?: string
  id: number
  label: string
  district: string
  services: Service[]
  coordinates?: [number, number]
}

export type AddressSuggestion = Address | { id: null; label: string; district: string; suggestion: string }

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

export const findLocalAddresses = (query: string, signal: AbortSignal) =>
  request<Address[]>('/public/addresses?' + new URLSearchParams({ q: query }), { signal })

export const findAddresses = (query: string, signal: AbortSignal) =>
  request<AddressSuggestion[]>(
    '/public/addresses?' + new URLSearchParams({ q: query, include_external: '1' }),
    { signal },
  )

export async function resolveAddress(suggestion: string, signal: AbortSignal) {
  const csrf = await csrfToken(signal)
  return request<Address>('/public/addresses/resolve', {
    method: 'POST',
    body: { suggestion },
    csrf,
    signal,
  })
}

export const getBuildingStatus = (id: number, service: Service, signal: AbortSignal) =>
  request<BuildingStatus>(`/public/buildings/${id}/status?service=${service}`, {
    signal,
  })

export const getReportStatus = (token: string, signal: AbortSignal) =>
  request<ReportStatus>(`/public/reports/${encodeURIComponent(token)}/status`, {
    signal,
  })

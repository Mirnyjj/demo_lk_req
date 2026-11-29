import { csrfToken, request } from './http'
import type { Address, Service } from './public'
import type { Page } from './contracts/dispatch'

export type ResidentProfile = {
  id: number
  username: string
  full_name: string
  email: string
  account_number: string
  address: Address | null
  services: Service[]
  available_services: Service[]
}
export type ProfileInput = { full_name: string; email: string; building_id: number; services: Service[] }
export type Registration = ProfileInput & { username: string; password: string; consent_version: string }
export const registrationConsentVersion = 'demo-2026-11-28'
export type ResidentReport = {
  id: string
  address: string
  service: Service | null
  description: string | null
  state: string
  received_at: string
  status_url: string | null
}

export async function accountWrite<T>(path: string, body: object, method: 'POST' | 'PATCH' = 'POST') {
  return request<T>('/resident/' + path, { method, body, csrf: await csrfToken() })
}
export const getResidentSession = async () =>
  (await request<ResidentProfile | undefined>('/resident/session')) ?? null
export const saveProfile = (body: ProfileInput) => accountWrite<ResidentProfile>('profile', body, 'PATCH')
export const getResidentReports = (page: number, signal: AbortSignal) =>
  request<Page<ResidentReport>>('/resident/reports?' + new URLSearchParams({ page: String(page) }), {
    signal,
  })

import { csrfToken, request } from './http'
import type {
  Bbox,
  Catalog,
  Filters,
  Page,
  Queue,
  Repair,
  RepairInput,
  Staff,
  View,
} from './contracts/dispatch'
import type { MapData } from './contracts/heatmap'

async function write<T>(path: string, body: object, method: 'POST' | 'PATCH' = 'POST') {
  return request<T>(path, { method, body, csrf: await csrfToken() })
}

export const getStaff = async (signal?: AbortSignal) =>
  (await request<Staff | undefined>('/session/me', { signal })) ?? null
export const login = (username: string, password: string) =>
  write<Staff>('/session/login', { username, password })
export const logout = () => write<void>('/session/logout', {})
export const getCatalog = (signal: AbortSignal) => request<Catalog>('/dispatch/catalog', { signal })

function dispatchQuery(filters: Partial<Filters>) {
  const params = new URLSearchParams()
  for (const [key, value] of Object.entries(filters)) {
    if (!value) continue
    if (key === 'created_from' || key === 'created_to') {
      params.set(key, value.length === 16 ? value + ':00+04:00' : value)
    } else {
      params.set(key, value)
    }
  }
  return params
}

export function getPage<T>(
  view: View,
  filters: Partial<Filters>,
  page: number,
  signal: AbortSignal,
  pageSize = 20,
) {
  const params = dispatchQuery(filters)
  params.set('page', String(page))
  params.set('page_size', String(pageSize))
  return request<Page<T>>(`/dispatch/${view}?${params}`, { signal })
}

export const getDetail = <T>(view: View, id: string, signal: AbortSignal) =>
  request<T>(`/dispatch/${view}/${encodeURIComponent(id)}`, { signal })

export const operate = <T>(view: View, id: string, action: string, payload: object) =>
  write<T>(`/dispatch/${view}/${encodeURIComponent(id)}/${action}`, payload)

export const createIncident = (reportIds: string[], reason: string) =>
  write<unknown>('/dispatch/incidents', { report_ids: reportIds, reason })

export const createRepair = (input: RepairInput) => write<Repair>('/dispatch/repairs', input)
export const updateRepair = (id: string, input: Partial<RepairInput> & { version: number }) =>
  write<Repair>(`/dispatch/repairs/${encodeURIComponent(id)}`, input, 'PATCH')

export function getMap(view: Queue, filters: Filters, bounds: Bbox, signal: AbortSignal) {
  const params = dispatchQuery(filters)
  params.set('view', view)
  params.set('bbox', bounds.join(','))
  return request<MapData>(`/dispatch/map?${params}`, { signal })
}

import { render } from '@testing-library/vue'
import { createPinia } from 'pinia'
import { vi } from 'vitest'
import type { Bbox, Filters, HeatmapFeature, MapData } from '../src/shared/api'
import DispatchMap from '../src/widgets/dispatch-workspace/ui/DispatchMap.vue'

const bbox: Bbox = [50.1, 53.1, 50.3, 53.3]
export const filters: Filters = {
  state: 'OPEN',
  service: '',
  priority: '',
  district_id: '',
  created_from: '',
  created_to: '',
}

export const house: HeatmapFeature = {
  type: 'Feature',
  geometry: { type: 'Point', coordinates: [50.2, 53.2] },
  properties: {
    id: 1,
    building_id: 1,
    label: 'Самара, ул. Авроры, 7',
    report_count: 0,
    intensity: 0,
    incident_ids: [],
    report_ids: [],
  },
}

export const mapData = (features: HeatmapFeature[]): MapData => ({
  evaluated_at: '2026-11-19T12:00:00Z',
  filters: { view: 'incidents', state: 'OPEN' },
  layers: { heatmap: { type: 'FeatureCollection', features } },
  scale: { min: 0, max: 10 },
})

export function renderMap() {
  return render(DispatchMap, {
    props: { bbox, filters, view: 'incidents', revision: 0 },
    global: { plugins: [createPinia()] },
  })
}

export function serveMap(handle: (url: URL, request: RequestInit) => Promise<Response>, key = '') {
  vi.stubGlobal('fetch', (path: string, request: RequestInit) => {
    const url = new URL(path, 'http://localhost')
    if (url.pathname.endsWith('/map-config')) return Promise.resolve(Response.json({ yandex_api_key: key }))
    if (url.pathname.endsWith('/dispatch/map')) return handle(url, request)
    throw new Error('Unexpected API endpoint: ' + url.pathname)
  })
}

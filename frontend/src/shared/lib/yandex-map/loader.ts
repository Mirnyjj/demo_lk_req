import type { MultiPolygon, Polygon } from 'geojson'
import customization from './customization.json'
import { request } from '@/shared/api'

export type LngLat = [number, number]
export type LngLatBounds = [LngLat, LngLat]
export type YandexLocation = { center: LngLat; zoom: number } | { bounds: LngLatBounds } | { zoom: number }
type Entity = object
type MapOptions = {
  location: YandexLocation
  mode?: 'auto' | 'vector'
  margin?: [number, number, number, number]
  zoomRange?: { min: number; max: number }
  behaviors?: string[]
}
type MapUpdate = { location: { bounds: LngLatBounds; zoom: number }; mapInAction: boolean }
export type YandexMap = {
  addChild(child: Entity): YandexMap
  removeChild(child: Entity): YandexMap
  update(options: { location: YandexLocation }): void
  destroy(): void
}
export type YandexMaps = {
  ready: Promise<void>
  YMap: new (element: HTMLElement, options: MapOptions) => YandexMap
  YMapDefaultSchemeLayer: new (options: { customization: typeof customization }) => Entity
  YMapDefaultFeaturesLayer: new (options?: object) => Entity
  YMapMarker: new (
    options: { coordinates: LngLat; zIndex?: number; blockEvents?: boolean },
    element: HTMLElement,
  ) => Entity
  YMapFeature: new (options: {
    geometry: MultiPolygon | Polygon
    style: { fill: string; fillOpacity: number; stroke: { color: string; width: number }[] }
    onClick?: (event: MouseEvent, mapEvent: { coordinates: LngLat }) => void
  }) => Entity
  YMapListener: new (options: { onUpdate: (update: MapUpdate) => void }) => Entity
}

declare global {
  interface Window {
    ymaps3?: YandexMaps
  }
}

let pending: Promise<YandexMaps | null> | undefined

function connect(key: string) {
  return new Promise<YandexMaps>((resolve, reject) => {
    const script = document.createElement('script')
    const url = new URL('https://api-maps.yandex.ru/v3/')
    url.search = new URLSearchParams({ apikey: key, lang: 'ru_RU' }).toString()
    script.src = url.href
    script.async = true
    script.referrerPolicy = 'origin'
    const timeout = setTimeout(() => fail(), 6000)
    function fail() {
      clearTimeout(timeout)
      script.remove()
      reject(new Error('Не удалось загрузить Яндекс Карты.'))
    }
    script.onerror = fail
    script.onload = async () => {
      const api = window.ymaps3
      if (!api) return fail()
      try {
        await api.ready
        clearTimeout(timeout)
        resolve(api)
      } catch {
        fail()
      }
    }
    document.head.append(script)
  })
}

export function loadYandexMaps() {
  if (!pending) {
    pending = request<{ yandex_api_key: string }>('/public/map-config', {
      signal: AbortSignal.timeout(2500),
    })
      .then(({ yandex_api_key }) => (yandex_api_key ? connect(yandex_api_key) : null))
      .catch((error) => {
        pending = undefined
        throw error
      })
  }
  return pending
}

export function createYandexMap(api: YandexMaps, element: HTMLElement, options: MapOptions) {
  const map = new api.YMap(element, { mode: 'auto', ...options })
  try {
    map.addChild(new api.YMapDefaultSchemeLayer({ customization }))
    map.addChild(new api.YMapDefaultFeaturesLayer())
    return map
  } catch (cause) {
    map.destroy()
    throw cause
  }
}

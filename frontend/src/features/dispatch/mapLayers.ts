import L from 'leaflet'
import type { Feature, Geometry } from 'geojson'
import type { MapData, MapLayer } from '../../shared/dispatchTypes'

export const layerNames: Record<MapLayer, string> = {
  zones: 'Зоны обслуживания',
  buildings: 'Дома с сигналами',
  repairs: 'Опубликованные работы',
  social_facilities: 'Социальные объекты',
}

export const layerColors: Record<MapLayer, string> = {
  zones: '#6d8e89',
  buildings: '#b85618',
  repairs: '#157975',
  social_facilities: '#535889',
}

export type MapItem = {
  key: string
  label: string
  description: string
  id?: string
  type?: 'incidents' | 'reports' | 'repairs'
}

export function mapItem(layer: MapLayer, feature: Feature<Geometry>, index: number): MapItem {
  const props = feature.properties || {}
  const key = layer + ':' + (props.id ?? props.building_id ?? index) + ':' + index
  const label = String(props.label ?? props.name ?? props.code ?? layerNames[layer])
  const id = props.incident_ids?.[0] || props.report_ids?.[0] || props.repair_id
  const type = props.incident_ids?.length
    ? 'incidents'
    : props.report_ids?.length
      ? 'reports'
      : props.repair_id
        ? 'repairs'
        : undefined
  const description =
    layer === 'buildings'
      ? [`Сигналов: ${props.report_count ?? 0}`, props.priority].filter(Boolean).join(' · ')
      : layerNames[layer]
  return { key, label, description, id, type }
}

export function mapPopup(item: MapItem, select: (item: MapItem) => void) {
  const container = document.createElement('div')
  const label = document.createElement('strong')
  const info = document.createElement('p')
  label.textContent = item.label
  info.textContent = item.description
  container.append(label, info)
  if (item.id && item.type) {
    const button = document.createElement('button')
    button.type = 'button'
    button.className = 'table-link'
    button.textContent = 'Открыть карточку'
    button.addEventListener('click', () => select(item))
    container.append(button)
  }
  return container
}

export function drawLayers(map: L.Map, data: MapData, select: (item: MapItem) => void) {
  const group = L.layerGroup().addTo(map)
  const items: MapItem[] = []
  for (const layer of Object.keys(layerNames) as MapLayer[]) {
    const collection = data.layers[layer]
    const points: MapItem[] = []
    const color = layerColors[layer]
    L.geoJSON(collection, {
      style: { color, weight: 1.5, fillColor: color, fillOpacity: 0.08 },
      pointToLayer: (feature, latLng) => {
        if (layer === 'buildings') {
          return L.circleMarker(latLng, {
            radius: 6,
            color: '#fff',
            weight: 1.5,
            fillColor: color,
            fillOpacity: 1,
          })
        }
        const icon = L.divIcon({
          className: layer === 'repairs' ? 'map-work-marker' : 'map-social-marker',
          iconSize: [12, 12],
          iconAnchor: [6, 6],
        })
        return L.marker(latLng, {
          icon,
          keyboard: true,
          title: String(feature.properties?.label || layerNames[layer]),
        })
      },
      onEachFeature: (feature, shape) => {
        const item = mapItem(layer, feature, points.length)
        points.push(item)
        shape.bindPopup(mapPopup(item, select))
      },
    }).addTo(group)
    items.push(...points)
  }
  return { group, items }
}

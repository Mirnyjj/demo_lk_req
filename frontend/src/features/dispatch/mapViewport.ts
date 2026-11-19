import L from 'leaflet'
import type { Bbox, MapData } from '../../shared/dispatchTypes'
import { drawLayers, type MapItem } from './mapLayers'

export type MapViewport = {
  draw(data: MapData, select: (item: MapItem) => void): MapItem[]
  clear(): void
  fit(bbox: Bbox): void
  zoomBy(delta: number): void
  destroy(): void
}

export function visibleBounds([west, south, east, north]: Bbox): Bbox {
  if (west >= east || east - west >= 360) [west, east] = [-180, 180]
  return [Math.max(-180, west), Math.max(-90, south), Math.min(180, east), Math.min(90, north)]
}

export function createLocalViewport(
  element: HTMLElement,
  initialBounds: Bbox,
  onBounds: (bbox: Bbox) => void,
): MapViewport {
  const map = L.map(element, {
    zoomControl: false,
    minZoom: 2,
    maxZoom: 20,
    attributionControl: false,
    worldCopyJump: true,
  }).setMaxBounds([
    [-85, -180],
    [85, 180],
  ])
  let group: L.LayerGroup | undefined
  function updateBounds() {
    const extent = map.getBounds()
    if (extent?.isValid()) {
      onBounds(visibleBounds([extent.getWest(), extent.getSouth(), extent.getEast(), extent.getNorth()]))
    }
  }
  function fit([west, south, east, north]: Bbox) {
    map.fitBounds(
      [
        [south, west],
        [north, east],
      ],
      { padding: [12, 12], maxZoom: 15, animate: false },
    )
    updateBounds()
  }
  map.on('moveend', updateBounds)
  fit(initialBounds)
  const resize = new ResizeObserver(() => map.invalidateSize())
  resize.observe(element)
  return {
    draw(data, select) {
      group?.remove()
      const drawn = drawLayers(map, data, select)
      group = drawn.group
      return drawn.items
    },
    clear: () => {
      group?.remove()
    },
    fit,
    zoomBy: (delta) => {
      map.setZoom(map.getZoom() + delta)
    },
    destroy() {
      resize.disconnect()
      map.remove()
    },
  }
}

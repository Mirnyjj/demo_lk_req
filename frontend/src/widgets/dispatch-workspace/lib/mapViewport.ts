import L from 'leaflet'
import type { Bbox, HeatmapFeature } from '@/shared/api'
import { createHeatmap } from './heatmap'

export type MapViewport = {
  draw(features: HeatmapFeature[]): void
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
  const heatmap = createHeatmap(element, ([longitude, latitude]) => {
    const { x, y } = map.latLngToContainerPoint([latitude, longitude])
    return [x, y]
  })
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
  map.on('move', heatmap.redraw).on('moveend', updateBounds)
  fit(initialBounds)
  const resize = new ResizeObserver(() => map.invalidateSize())
  resize.observe(element)
  return {
    draw: heatmap.draw,
    clear: heatmap.clear,
    fit,
    zoomBy: (delta) => {
      map.setZoom(map.getZoom() + delta)
    },
    destroy() {
      resize.disconnect()
      heatmap.destroy()
      map.remove()
    },
  }
}

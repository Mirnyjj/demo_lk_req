import type { Bbox } from '@/shared/api'
import { createYandexMap, type LngLatBounds, type YandexMaps } from '@/shared/lib'
import { createHeatmap } from './heatmap'
import { visibleBounds, type MapViewport } from './mapViewport'

function yandexBounds([west, south, east, north]: Bbox): LngLatBounds {
  return [
    [west, north],
    [east, south],
  ]
}

export function createYandexViewport(
  api: YandexMaps,
  element: HTMLElement,
  initialBounds: Bbox,
  onBounds: (bbox: Bbox) => void,
): MapViewport {
  const map = createYandexMap(api, element, {
    location: { bounds: yandexBounds(initialBounds) },
    margin: [12, 12, 12, 12],
    zoomRange: { min: 2, max: 20 },
    behaviors: ['drag', 'scrollZoom', 'pinchZoom', 'dblClick'],
  })
  const heatmap = createHeatmap(element, (coordinates) => {
    const [longitude, latitude] = map.center
    const center = map.projection.toWorldCoordinates([longitude, latitude])
    const point = map.projection.toWorldCoordinates(coordinates)
    // World coordinates span [-1, 1]. The Yandex tile size at zoom zero is 256 CSS pixels.
    const pixelsPerWorldUnit = 2 ** (map.zoom + 7)
    const dx = point.x - center.x
    const nearestWorld = dx - 2 * Math.round(dx / 2)
    return [
      element.clientWidth / 2 + nearestWorld * pixelsPerWorldUnit,
      element.clientHeight / 2 - (point.y - center.y) * pixelsPerWorldUnit,
    ]
  })

  function update(bounds: LngLatBounds, mapInAction: boolean) {
    heatmap.redraw()
    if (mapInAction || !bounds) return
    const [[west, north], [east, south]] = bounds
    onBounds(visibleBounds([west, south, east, north]))
  }

  try {
    map.addChild(
      new api.YMapListener({
        onUpdate: ({ location, mapInAction }) => update(location.bounds, mapInAction),
        onResize: ({ mapInAction }) => update(map.bounds, mapInAction),
      }),
    )
    update(map.bounds, false)
  } catch (cause) {
    heatmap.destroy()
    map.destroy()
    throw cause
  }

  return {
    draw: heatmap.draw,
    clear: heatmap.clear,
    fit: (bbox) => map.update({ location: { bounds: yandexBounds(bbox) } }),
    zoomBy: (delta) => map.update({ location: { zoom: map.zoom + delta } }),
    destroy() {
      heatmap.destroy()
      map.destroy()
    },
  }
}

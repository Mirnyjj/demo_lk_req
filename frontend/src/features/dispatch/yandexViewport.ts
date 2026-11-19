import type { Bbox, MapData, MapLayer } from '../../shared/dispatchTypes'
import { createYandexMap, type LngLat, type LngLatBounds, type YandexMaps } from '../../shared/yandexMap'
import { visibleBounds, type MapViewport } from './mapViewport'
import { layerColors, layerNames, mapItem, mapPopup, type MapItem } from './mapLayers'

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
  let zoom = 12
  let popup: object | undefined
  const features: object[] = []
  map.addChild(
    new api.YMapListener({
      onUpdate({ location, mapInAction }) {
        zoom = location.zoom
        if (mapInAction || !location.bounds) return
        const [[west, north], [east, south]] = location.bounds
        onBounds(visibleBounds([west, south, east, north]))
      },
    }),
  )

  function clear() {
    if (popup) map.removeChild(popup)
    popup = undefined
    for (const feature of features.splice(0)) map.removeChild(feature)
  }

  function draw(data: MapData, select: (item: MapItem) => void) {
    return (Object.keys(layerNames) as MapLayer[]).flatMap((layer) =>
      data.layers[layer].features.map((feature, index) => {
        const item = mapItem(layer, feature, index)
        const geometry = feature.geometry
        const color = layerColors[layer]
        function open(coordinates: LngLat) {
          if (popup) map.removeChild(popup)
          const content = mapPopup(item, select)
          content.className = 'yandex-popup'
          popup = new api.YMapMarker({ coordinates, zIndex: 100, blockEvents: true }, content)
          map.addChild(popup)
        }
        if (geometry.type === 'Point') {
          const coordinates: LngLat = [geometry.coordinates[0], geometry.coordinates[1]]
          const button = document.createElement('button')
          button.type = 'button'
          button.className = 'yandex-point swatch-' + layer
          button.style.background = color
          button.setAttribute('aria-label', item.label)
          button.addEventListener('click', () => open(coordinates))
          features.push(new api.YMapMarker({ coordinates, blockEvents: true }, button))
        } else if (geometry.type === 'Polygon' || geometry.type === 'MultiPolygon') {
          features.push(
            new api.YMapFeature({
              geometry,
              style: { fill: color, fillOpacity: 0.14, stroke: [{ color, width: 1.5 }] },
              onClick: (_, event) => open(event.coordinates),
            }),
          )
        }
        return item
      }),
    )
  }
  return {
    draw(data, select) {
      clear()
      const items = draw(data, select)
      for (const feature of features) map.addChild(feature)
      return items
    },
    clear,
    fit: (bbox) => map.update({ location: { bounds: yandexBounds(bbox) } }),
    zoomBy: (delta) => map.update({ location: { zoom: zoom + delta } }),
    destroy: () => map.destroy(),
  }
}

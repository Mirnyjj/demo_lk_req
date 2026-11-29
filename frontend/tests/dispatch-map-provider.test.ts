import { cleanup } from '@testing-library/vue'
import { afterEach, expect, it, vi } from 'vitest'
import { house, mapData, renderMap, serveMap } from './dispatch-heatmap-fixtures'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

it('сообщает об отказе Яндекс Карт и оставляет доступной локальную схему обращений', async () => {
  vi.stubGlobal(
    'ResizeObserver',
    class {
      observe() {}
      disconnect() {}
    },
  )
  vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue(null)
  const append = document.head.append.bind(document.head)
  vi.spyOn(document.head, 'append').mockImplementation((...nodes) => {
    append(...nodes)
    for (const node of nodes) {
      if (node instanceof HTMLScriptElement && new URL(node.src).hostname === 'api-maps.yandex.ru') {
        queueMicrotask(() => node.dispatchEvent(new Event('error')))
      }
    }
  })
  serveMap(async () => Response.json(mapData([house])), 'test-key')

  const map = renderMap()
  await map.findByRole('button', { name: /Локальная схема/ })
  await map.findByText(house.properties.label)
  expect(map.container.querySelector('.leaflet-container')).toBeTruthy()
  expect(map.getByRole('status')).toBeTruthy()
})

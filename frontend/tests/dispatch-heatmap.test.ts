import { cleanup, waitFor } from '@testing-library/vue'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { filters, house, mapData, renderMap, serveMap } from './dispatch-heatmap-fixtures'

let image: ImageData | undefined

beforeEach(() => {
  image = undefined
  vi.stubGlobal(
    'ResizeObserver',
    class {
      observe() {}
      disconnect() {}
    },
  )
  vi.spyOn(Element.prototype, 'clientWidth', 'get').mockReturnValue(640)
  vi.spyOn(Element.prototype, 'clientHeight', 'get').mockReturnValue(360)
  vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue({
    createImageData: (width: number, height: number) => ({
      width,
      height,
      data: new Uint8ClampedArray(width * height * 4),
    }),
    putImageData: (pixels: ImageData) => {
      image = pixels
    },
    clearRect: () => {
      image = undefined
    },
  } as unknown as CanvasRenderingContext2D)
})

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

function deferredResponse() {
  let resolve!: (response: Response) => void
  const promise = new Promise<Response>((complete) => {
    resolve = complete
  })
  return { promise, resolve }
}

it('рисует плавное зелёное пятно для соседних домов без обращений', async () => {
  const neighbor = { ...house, properties: { ...house.properties, id: 2, building_id: 2 } }
  serveMap(async () => Response.json(mapData([house, neighbor])))
  renderMap()
  await waitFor(() => expect(image).toBeDefined())
  const values = image!.data
  const alpha = new Set<number>()
  for (let i = 0; i < values.length; i += 4) {
    if (!values[i + 3]) continue
    expect(values[i + 1]).toBeGreaterThan(values[i])
    alpha.add(values[i + 3])
  }
  expect(alpha.size).toBeGreaterThan(5)
})

it('рисует красный центр с переходом через жёлтый к зелёному при максимальной интенсивности', async () => {
  const saturated = {
    ...house,
    properties: {
      ...house.properties,
      report_count: 10,
      intensity: 1,
      incident_ids: ['00000000-0000-4000-8000-000000000001'],
      report_ids: Array.from({ length: 10 }, (_, index) => `00000000-0000-4000-8000-00000000001${index}`),
    },
  }
  serveMap(async () => Response.json(mapData([saturated])))
  renderMap()
  await waitFor(() => expect(image).toBeDefined())
  const { data, width } = image!
  let center = 0
  for (let i = 0; i < data.length; i += 4) {
    if (data[i + 3] > data[center + 3]) center = i
  }
  const [red, green, blue, alpha] = data.slice(center, center + 4)
  expect(alpha).toBeGreaterThan(0)
  expect(red).toBeGreaterThan(2 * Math.max(green, blue))

  const rowStart = Math.floor(center / (width * 4)) * width * 4
  let yellow = -1
  let greenEdge = -1
  for (let i = center - 4; i >= rowStart && data[i + 3] > 0; i -= 4) {
    const [r, g, b] = data.slice(i, i + 3)
    if (yellow < 0 && r > g && r < 1.5 * g && g > 2 * b) yellow = i
    if (greenEdge < 0 && g > Math.max(r, b)) greenEdge = i
  }
  expect(greenEdge).toBeGreaterThan(rowStart)
  expect(yellow).toBeGreaterThan(greenEdge)
  expect(data[rowStart + 3]).toBe(0)
})

it('стирает данные старого фильтра, игнорирует его поздний ответ и очищает карту при отказе', async () => {
  const stale = deferredResponse()
  const denied = deferredResponse()
  const requests: { service: string | null; signal: AbortSignal | null | undefined }[] = []
  serveMap(async (url, request) => {
    const service = url.searchParams.get('service')
    requests.push({ service, signal: request.signal })
    if (service === 'POWER') return stale.promise
    if (service === 'HOT_WATER') return denied.promise
    return Response.json(mapData([house]))
  })
  const view = renderMap()
  await waitFor(() => expect(image).toBeDefined())
  await view.rerender({ filters: { ...filters, service: 'POWER' } })
  await waitFor(() => expect(requests.at(-1)?.service).toBe('POWER'))
  expect(image).toBeUndefined()
  await view.rerender({ filters: { ...filters, service: 'HOT_WATER' } })
  await waitFor(() => expect(requests.at(-1)?.service).toBe('HOT_WATER'))
  expect(requests.at(-2)?.signal?.aborted).toBe(true)
  stale.resolve(Response.json(mapData([house])))
  denied.resolve(Response.json({ code: 'PERMISSION_DENIED', message: 'Доступ запрещён' }, { status: 403 }))
  await view.findByRole('alert')
  expect(image).toBeUndefined()

  const pending = deferredResponse()
  serveMap(async (url, request) => {
    requests.push({ service: url.searchParams.get('service'), signal: request.signal })
    return pending.promise
  })
  await view.rerender({ filters: { ...filters, service: 'HEATING' } })
  await waitFor(() => expect(requests.at(-1)?.service).toBe('HEATING'))
  const canvas = view.container.querySelector('canvas')!
  expect(canvas.parentElement).not.toBeNull()
  view.unmount()
  expect(requests.at(-1)?.signal?.aborted).toBe(true)
  expect(canvas.parentElement).toBeNull()
  pending.resolve(Response.json(mapData([house])))
})

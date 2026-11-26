import { mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { expect, it, vi } from 'vitest'
import { BuildingManager } from '../src/features/dispatch-actions'
import DispatchWorkspace from '../src/widgets/dispatch-workspace/ui/DispatchWorkspace.vue'
import { TestSocket } from './live-socket'

it('обновляет границы карты после регистрации дома вне прежней области', async () => {
  const originalBounds = [50.13, 53.18, 50.16, 53.2]
  const expandedBounds = [50.1, 53.18, 50.16, 53.2]
  let registered = false
  vi.stubGlobal(
    'WebSocket',
    class {
      addEventListener() {}
      close() {}
    },
  )
  vi.stubGlobal('fetch', async (path: string) => {
    const url = new URL(path, 'http://localhost')
    if (url.pathname.endsWith('/catalog')) {
      return Response.json({
        districts: [{ id: 1, name: 'Северный', city: 'Теплогород' }],
        bbox: registered ? expandedBounds : originalBounds,
      })
    }
    if (url.pathname.endsWith('/incidents')) {
      return Response.json({ count: 0, next: null, previous: null, results: [] })
    }
    throw new Error('Unexpected API endpoint: ' + url.pathname)
  })
  const workspace = mount(DispatchWorkspace, { global: { plugins: [createPinia()] } })
  try {
    const manager = workspace.getComponent(BuildingManager)
    await vi.waitFor(() => expect(manager.props('catalog')?.bbox).toEqual(originalBounds))
    registered = true
    manager.vm.$emit('saved')
    await vi.waitFor(() => expect(manager.props('catalog')?.bbox).toEqual(expandedBounds))
  } finally {
    workspace.unmount()
    vi.unstubAllGlobals()
  }
})

it('перечитывает справочник, когда старый ответ приходит во время накопления live-событий', async () => {
  vi.useFakeTimers()
  TestSocket.instances = []
  vi.stubGlobal('WebSocket', TestSocket)
  const originalBounds = [50.13, 53.18, 50.16, 53.2]
  const expandedBounds = [50.1, 53.18, 50.16, 53.2]
  let resolvePrevious!: (response: Response) => void
  const previous = new Promise<Response>((resolve) => (resolvePrevious = resolve))
  let reads = 0
  vi.stubGlobal('fetch', async (path: string) => {
    const url = new URL(path, 'http://localhost')
    if (url.pathname.endsWith('/catalog')) {
      reads++
      if (reads === 2) return previous
      return Response.json({ districts: [], bbox: reads === 1 ? originalBounds : expandedBounds })
    }
    return Response.json({ count: 0, next: null, previous: null, results: [] })
  })
  const workspace = mount(DispatchWorkspace, { global: { plugins: [createPinia()] } })
  try {
    const manager = workspace.getComponent(BuildingManager)
    const socket = TestSocket.instances[0]
    socket.dispatchEvent(new Event('open'))
    await vi.advanceTimersByTimeAsync(0)
    expect(reads).toBe(2)
    socket.message({ event_id: 'building-saved', entity_type: 'catalog', entity_id: '0', version: 1 })
    resolvePrevious(Response.json({ districts: [], bbox: originalBounds }))
    await vi.advanceTimersByTimeAsync(100)
    expect(manager.props('catalog')?.bbox).toEqual(expandedBounds)
  } finally {
    workspace.unmount()
    vi.useRealTimers()
    vi.unstubAllGlobals()
    TestSocket.instances = []
  }
})

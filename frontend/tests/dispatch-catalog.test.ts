import { mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { expect, it, vi } from 'vitest'
import { BuildingManager } from '../src/features/dispatch-actions'
import DispatchWorkspace from '../src/widgets/dispatch-workspace/ui/DispatchWorkspace.vue'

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

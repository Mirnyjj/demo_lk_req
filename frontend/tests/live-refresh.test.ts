import { cleanup, render } from '@testing-library/vue'
import { defineComponent, type Ref } from 'vue'
import { afterEach, expect, it, vi } from 'vitest'
import { useLive } from '../src/widgets/dispatch-workspace/model/useLive'
import { TestSocket } from './live-socket'

afterEach(() => {
  cleanup()
  vi.useRealTimers()
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
  TestSocket.instances = []
})

function mountLive() {
  vi.useFakeTimers()
  vi.stubGlobal('WebSocket', TestSocket)
  vi.spyOn(document, 'visibilityState', 'get').mockReturnValue('visible')
  let requests = 0
  let catalogs = 0
  let connected!: Ref<boolean>
  const view = render(
    defineComponent({
      setup() {
        connected = useLive(
          () => {
            requests++
          },
          new Map([['repair:one', 2]]),
          () => {
            catalogs++
          },
        )
        return () => null
      },
    }),
  )
  const socket = TestSocket.instances[0]
  socket.dispatchEvent(new Event('open'))
  return { view, socket, connected, requests: () => requests, catalogs: () => catalogs }
}

it('объединяет live-события, включая каталог и состояние обработки при той же версии ремонта', async () => {
  const app = mountLive()
  const repair = { event_id: 'r', entity_type: 'repair', entity_id: 'one', version: 2 }
  app.socket.message(repair)
  app.socket.message({ ...repair, event_id: 'c', entity_type: 'catalog' })
  app.socket.message({ ...repair, event_id: 'p', entity_type: 'repair_processing' })
  expect(app.catalogs()).toBe(2)
  await vi.advanceTimersByTimeAsync(100)
  expect(app.requests()).toBe(2)
  app.socket.message(repair)
  await vi.advanceTimersByTimeAsync(100)
  expect(app.requests()).toBe(2)
  app.socket.message({ ...repair, event_id: 'p2', entity_type: 'repair_processing', version: 3 })
  await vi.advanceTimersByTimeAsync(100)
  expect(app.requests()).toBe(3)
})

it('переподключается без pong, игнорирует старый сокет и очищает таймеры при уходе', async () => {
  const app = mountLive()
  app.socket.autoPong = false
  await vi.advanceTimersByTimeAsync(20_000)
  expect(app.socket.sent).toEqual([{ type: 'ping' }])
  await vi.advanceTimersByTimeAsync(10_000)
  expect(app.connected.value).toBe(false)
  await vi.advanceTimersByTimeAsync(1_000)
  const next = TestSocket.instances[1]
  next.dispatchEvent(new Event('open'))
  expect(app.connected.value).toBe(true)
  const requests = app.requests()
  app.socket.message({ event_id: 'old', entity_type: 'report', entity_id: 'one', version: 1 })
  await vi.advanceTimersByTimeAsync(100)
  expect(app.requests()).toBe(requests)
  app.view.unmount()
  await vi.advanceTimersByTimeAsync(60_000)
  expect(TestSocket.instances).toHaveLength(2)
})

it('событие online восстанавливает соединение и перечитывает пропущенные изменения справочника', async () => {
  const app = mountLive()
  app.socket.close()
  const catalogs = app.catalogs()
  window.dispatchEvent(new Event('online'))
  expect(TestSocket.instances).toHaveLength(2)
  TestSocket.instances[1].dispatchEvent(new Event('open'))
  expect(app.catalogs()).toBeGreaterThan(catalogs)
  await vi.advanceTimersByTimeAsync(1_000)
  expect(TestSocket.instances).toHaveLength(2)
})


it('не пересоздаёт активный сокет при online и сверяет состояние', () => {
  const app = mountLive()
  window.dispatchEvent(new Event('online'))
  expect(TestSocket.instances).toHaveLength(1)
  expect(app.requests()).toBe(2)
  app.view.unmount()
})

it('не создаёт несколько сокетов при повторных online во время подключения', () => {
  const app = mountLive()
  app.socket.close()
  window.dispatchEvent(new Event('online'))
  window.dispatchEvent(new Event('online'))
  expect(TestSocket.instances).toHaveLength(2)
  app.view.unmount()
})

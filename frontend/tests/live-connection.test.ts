import { cleanup, render } from '@testing-library/vue'
import { defineComponent } from 'vue'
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

it('восстанавливается через REST при недоступном WebSocket и после подключения', async () => {
  vi.useFakeTimers()
  vi.stubGlobal('WebSocket', TestSocket)
  vi.spyOn(document, 'visibilityState', 'get').mockReturnValue('visible')
  let requests = 0
  render(
    defineComponent({
      setup() {
        useLive(() => {
          requests++
        }, new Map())
        return () => null
      },
    }),
  )

  TestSocket.instances[0].close()
  expect(requests).toBe(0)
  await vi.advanceTimersByTimeAsync(1_000)
  TestSocket.instances[1].close()
  await vi.advanceTimersByTimeAsync(16_000)
  expect(requests).toBe(1)

  const recovered = TestSocket.instances.at(-1)!
  recovered.dispatchEvent(new Event('open'))
  expect(requests).toBe(2)
  await vi.advanceTimersByTimeAsync(60_000)
  expect(requests).toBe(2)
  expect(recovered.sent).toEqual([{ type: 'ping' }, { type: 'ping' }, { type: 'ping' }])

  document.dispatchEvent(new Event('visibilitychange'))
  expect(requests).toBe(3)
})

it('закрывает зависшее подключение и восстанавливает обновления через новый сокет', async () => {
  vi.useFakeTimers()
  vi.stubGlobal('WebSocket', TestSocket)
  const refresh = vi.fn()
  render(
    defineComponent({
      setup() {
        useLive(refresh, new Map())
        return () => null
      },
    }),
  )

  const stalled = TestSocket.instances[0]
  const closed = vi.fn()
  stalled.addEventListener('close', closed)
  await vi.advanceTimersByTimeAsync(11_000)
  expect(closed).toHaveBeenCalledOnce()
  expect(TestSocket.instances).toHaveLength(2)
  stalled.dispatchEvent(new Event('open'))
  expect(refresh).not.toHaveBeenCalled()
  TestSocket.instances[1].dispatchEvent(new Event('open'))
  expect(refresh).toHaveBeenCalledOnce()
})

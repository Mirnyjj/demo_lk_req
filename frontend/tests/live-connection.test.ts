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
  await vi.advanceTimersByTimeAsync(14_000)
  expect(requests).toBe(1)

  TestSocket.instances[2].dispatchEvent(new Event('open'))
  expect(requests).toBe(2)
  await vi.advanceTimersByTimeAsync(29_999)
  expect(requests).toBe(2)
  await vi.advanceTimersByTimeAsync(1)
  expect(requests).toBe(3)
  await vi.advanceTimersByTimeAsync(30_000)
  expect(requests).toBe(4)
  expect(TestSocket.instances[2].sent).toEqual([{ type: 'ping' }, { type: 'ping' }, { type: 'ping' }])

  document.dispatchEvent(new Event('visibilitychange'))
  expect(requests).toBe(5)
})

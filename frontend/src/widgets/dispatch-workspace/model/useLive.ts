import { onBeforeUnmount, onMounted, ref } from 'vue'
import { shouldRefresh } from '@/entities/dispatch-record'
import { createLiveHeartbeat } from '../lib/liveHeartbeat'
import { readLiveMessage } from '../lib/liveMessages'

export function useLive(refresh: () => void, versions: Map<string, number>, invalidateCatalog?: () => void) {
  const connected = ref(false)
  let socket: WebSocket | undefined
  let heartbeat: ReturnType<typeof createLiveHeartbeat> | undefined
  let reconnect: ReturnType<typeof setTimeout>
  let opening: ReturnType<typeof setTimeout>
  let poll: ReturnType<typeof setInterval> | undefined
  let queuedRefresh: ReturnType<typeof setTimeout> | undefined
  let stopped = false
  let connecting = false
  let reconnectDelay = 1000
  const seen = new Set<string>()

  function resync() {
    invalidateCatalog?.()
    refresh()
  }

  function visibleRefresh() {
    if (document.visibilityState === 'visible') resync()
  }

  function schedulePoll() {
    if (connected.value) {
      clearInterval(poll)
      poll = undefined
    } else if (!poll) poll = setInterval(visibleRefresh, 15_000)
  }

  function disconnect() {
    const previous = socket
    socket = undefined
    clearTimeout(opening)
    heartbeat?.stop()
    heartbeat = undefined
    previous?.close()
  }

  function connectionLost() {
    connecting = false
    const wasConnected = connected.value
    disconnect()
    connected.value = false
    schedulePoll()
    if (wasConnected) resync()
    clearTimeout(reconnect)
    reconnect = setTimeout(connect, reconnectDelay)
    reconnectDelay = Math.min(reconnectDelay * 2, 30_000)
  }

  function connect() {
    if (stopped || connecting || connected.value) return
    clearTimeout(reconnect)
    disconnect()
    connected.value = false
    connecting = true
    schedulePoll()
    const protocol = location.protocol === 'https:' ? 'wss:' : 'ws:'
    try {
      const current = new WebSocket(`${protocol}//${location.host}/ws/dispatch/`)
      socket = current
      const lost = () => {
        if (!stopped && socket === current) connectionLost()
      }
      opening = setTimeout(lost, 10_000)
      const keepalive = createLiveHeartbeat(current, lost)
      heartbeat = keepalive
      current.addEventListener('open', () => {
        if (stopped || socket !== current) return
        clearTimeout(opening)
        connecting = false
        connected.value = true
        reconnectDelay = 1000
        schedulePoll()
        keepalive.start()
        resync()
      })
      current.addEventListener('message', ({ data }) => {
        if (stopped || socket !== current) return
        const event = readLiveMessage(data)
        if (event === 'pong') return keepalive.acknowledge()
        if (!event || !shouldRefresh(event, versions, seen)) return
        if (event.entity_type === 'catalog') invalidateCatalog?.()
        if (queuedRefresh) return
        queuedRefresh = setTimeout(() => {
          queuedRefresh = undefined
          refresh()
        }, 100)
      })
      current.addEventListener('close', lost)
      current.addEventListener('error', lost)
    } catch {
      connectionLost()
    }
  }

  function online() {
    if (connected.value) {
      resync()
      return
    }
    connect()
  }

  onMounted(() => {
    connect()
    document.addEventListener('visibilitychange', visibleRefresh)
    window.addEventListener('online', online)
  })
  onBeforeUnmount(() => {
    stopped = true
    clearTimeout(reconnect)
    clearTimeout(queuedRefresh)
    clearInterval(poll)
    disconnect()
    document.removeEventListener('visibilitychange', visibleRefresh)
    window.removeEventListener('online', online)
  })
  return connected
}

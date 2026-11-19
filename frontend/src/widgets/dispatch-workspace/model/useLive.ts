import { onBeforeUnmount, onMounted, ref } from 'vue'
import { shouldRefresh, type LiveEvent } from '@/entities/dispatch-record'

function parseEvent(data: string): LiveEvent | null {
  try {
    const event = JSON.parse(data)
    const entity = String(event?.entity_type).toLowerCase()
    if (
      typeof event?.event_id !== 'string' ||
      typeof event.entity_id !== 'string' ||
      !Number.isInteger(event.version) ||
      !['incident', 'report', 'repair'].includes(entity)
    )
      return null
    return { ...event, entity_type: entity }
  } catch {
    return null
  }
}

export function useLive(refresh: () => void, versions: Map<string, number>) {
  const connected = ref(false)
  let socket: WebSocket | undefined
  let reconnect: ReturnType<typeof setTimeout>
  let poll: ReturnType<typeof setInterval>
  let queuedRefresh: ReturnType<typeof setTimeout> | undefined
  let stopped = false
  let reconnectDelay = 1000
  const seen = new Set<string>()

  function visibleRefresh() {
    if (document.visibilityState === 'visible') refresh()
  }

  function schedulePoll() {
    clearInterval(poll)
    poll = setInterval(visibleRefresh, connected.value ? 30_000 : 15_000)
  }

  function connectionLost() {
    if (connected.value) {
      connected.value = false
      schedulePoll()
      refresh()
    }
    reconnect = setTimeout(connect, reconnectDelay)
    reconnectDelay = Math.min(reconnectDelay * 2, 30_000)
  }

  function connect() {
    if (stopped) return
    const protocol = location.protocol === 'https:' ? 'wss:' : 'ws:'
    try {
      socket = new WebSocket(`${protocol}//${location.host}/ws/dispatch/`)
      socket.addEventListener('open', () => {
        if (stopped) return
        connected.value = true
        reconnectDelay = 1000
        schedulePoll()
        refresh()
      })
      socket.addEventListener('message', ({ data }) => {
        const event = typeof data === 'string' ? parseEvent(data) : null
        if (!event || !shouldRefresh(event, versions, seen) || queuedRefresh) return
        queuedRefresh = setTimeout(() => {
          queuedRefresh = undefined
          refresh()
        }, 100)
      })
      socket.addEventListener('close', () => {
        if (!stopped) connectionLost()
      })
    } catch {
      connectionLost()
    }
  }

  onMounted(() => {
    schedulePoll()
    connect()
    document.addEventListener('visibilitychange', visibleRefresh)
  })
  onBeforeUnmount(() => {
    stopped = true
    clearTimeout(reconnect)
    clearTimeout(queuedRefresh)
    clearInterval(poll)
    socket?.close()
    document.removeEventListener('visibilitychange', visibleRefresh)
  })
  return connected
}

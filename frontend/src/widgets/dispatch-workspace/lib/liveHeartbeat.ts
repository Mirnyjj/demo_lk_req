export function createLiveHeartbeat(socket: WebSocket, lost: () => void) {
  let interval: ReturnType<typeof setInterval> | undefined
  let deadline: ReturnType<typeof setTimeout> | undefined
  function acknowledge() {
    clearTimeout(deadline)
    deadline = undefined
  }
  function stop() {
    clearInterval(interval)
    acknowledge()
  }
  return {
    acknowledge,
    stop,
    start() {
      stop()
      interval = setInterval(() => {
        deadline = setTimeout(lost, 10_000)
        try {
          socket.send(JSON.stringify({ type: 'ping' }))
        } catch {
          lost()
        }
      }, 20_000)
    },
  }
}

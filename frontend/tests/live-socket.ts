export class TestSocket extends EventTarget {
  static instances: TestSocket[] = []
  sent: unknown[] = []
  autoPong = true

  constructor() {
    super()
    TestSocket.instances.push(this)
  }

  message(payload: unknown) {
    this.dispatchEvent(new MessageEvent('message', { data: JSON.stringify(payload) }))
  }

  send(data: string) {
    const payload = JSON.parse(data)
    this.sent.push(payload)
    if (this.autoPong && payload.type === 'ping') this.message({ type: 'pong' })
  }

  close() {
    this.dispatchEvent(new Event('close'))
  }
}

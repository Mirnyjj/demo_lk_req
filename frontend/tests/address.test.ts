import { cleanup, fireEvent, render, screen } from '@testing-library/vue'
import { afterEach, expect, it, vi } from 'vitest'
import { defineComponent, nextTick, ref } from 'vue'
import type { Address } from '../src/shared/api'
import AddressSearch from '../src/entities/address/ui/AddressSearch.vue'

const beacons: Address = {
  id: 7,
  label: 'Теплоград, Маячная, 8',
  district: 'Северный',
  services: ['HEATING'],
}
const spruce: Address = {
  id: 8,
  label: 'Теплоград, Еловая, 4',
  district: 'Северный',
  services: ['HEATING'],
}

afterEach(() => {
  cleanup()
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

it('очищает внешний сброс выбора и сохраняет новый поисковый запрос', async () => {
  const selected = ref<Address | null>(beacons)
  render(
    defineComponent({
      components: { AddressSearch },
      setup: () => ({ selected }),
      template: '<AddressSearch v-model="selected" />',
    }),
  )
  const input = screen.getByRole('combobox')
  await fireEvent.update(input, 'Ел')
  expect(input).toHaveProperty('value', 'Ел')
  selected.value = spruce
  await nextTick()
  expect(input).toHaveProperty('value', spruce.label)
  selected.value = null
  await nextTick()
  expect(input).toHaveProperty('value', '')
})

it('отбрасывает поздние подсказки и выбирает текущий адрес клавиатурой', async () => {
  vi.useFakeTimers()
  const pending = new Map<string, { finish: (response: Response) => void; signal: AbortSignal }>()
  vi.stubGlobal(
    'fetch',
    (url: string, options: RequestInit) =>
      new Promise<Response>((finish) => {
        const query = new URL(url, location.origin).searchParams.get('q')!
        pending.set(query, { finish, signal: options.signal! })
      }),
  )

  const view = render(AddressSearch, { props: { modelValue: null } })
  const input = screen.getByRole('combobox')
  await fireEvent.update(input, 'Ма')
  await vi.advanceTimersByTimeAsync(249)
  expect(pending.size).toBe(0)
  await vi.advanceTimersByTimeAsync(1)
  await fireEvent.update(input, 'Ел')
  expect(pending.get('Ма')?.signal.aborted).toBe(true)
  await vi.advanceTimersByTimeAsync(250)

  pending.get('Ел')?.finish(Response.json([spruce]))
  await vi.advanceTimersByTimeAsync(0)
  pending.get('Ма')?.finish(Response.json([beacons]))
  await vi.advanceTimersByTimeAsync(0)
  expect(screen.getAllByRole('option')).toHaveLength(1)
  expect(screen.getByRole('option').textContent).toContain(spruce.label)

  await fireEvent.keyDown(input, { key: 'ArrowDown' })
  await fireEvent.keyDown(input, { key: 'Enter' })
  expect(view.emitted()['update:modelValue']).toContainEqual([spruce])
  expect(screen.queryByRole('listbox')).toBeNull()
})

it('получает координаты внешнего адреса после выбора подсказки', async () => {
  vi.useFakeTimers()
  const calls: { url: string; options: RequestInit }[] = []
  const house = { ...beacons, coordinates: [50.6, 53.4] }
  vi.stubGlobal('fetch', async (url: string, options: RequestInit) => {
    calls.push({ url, options })
    if (url.endsWith('/resolve')) return Response.json(house)
    if (url.endsWith('/session')) return Response.json({ csrf_token: 'csrf' })
    if (new URL(url, location.origin).searchParams.get('include_external') !== '1') return Response.json([])
    return Response.json([{ id: null, suggestion: 'signed.suggestion', label: house.label, district: '' }])
  })

  const view = render(AddressSearch, { props: { modelValue: null } })
  await fireEvent.update(screen.getByRole('combobox'), 'Маячная 8')
  await vi.advanceTimersByTimeAsync(250)
  expect(calls.some(({ url }) => url.endsWith('/resolve'))).toBe(false)

  await fireEvent.click(screen.getByRole('option'))
  await vi.advanceTimersByTimeAsync(0)
  const resolution = calls.find(({ url }) => url.endsWith('/resolve'))?.options
  expect(resolution?.method).toBe('POST')
  expect(new Headers(resolution?.headers).get('X-CSRFToken')).toBe('csrf')
  expect(JSON.parse(resolution?.body as string)).toEqual({ suggestion: 'signed.suggestion' })
  expect(view.emitted()['update:modelValue']).toContainEqual([house])
})

it('не отдаёт Enter и первый Escape форме, пока открыт список адресов', async () => {
  vi.useFakeTimers()
  vi.stubGlobal('fetch', async () => Response.json([spruce]))
  const { emitted } = render(AddressSearch, { props: { modelValue: null } })
  const input = screen.getByRole('combobox')
  input.focus()
  await fireEvent.update(input, 'Ел')
  await vi.advanceTimersByTimeAsync(250)
  expect(screen.getByRole('option').textContent).toContain(spruce.label)

  function press(key: string) {
    const event = new KeyboardEvent('keydown', { key, bubbles: true, cancelable: true })
    input.dispatchEvent(event)
    return event.defaultPrevented
  }
  const enterHandled = press('Enter')
  const escapeHandled = press('Escape')
  await nextTick()
  expect([enterHandled, escapeHandled]).toEqual([true, true])
  expect(screen.queryByRole('listbox')).toBeNull()
  expect(document.activeElement).toBe(input)
  expect(emitted()['update:modelValue'] ?? []).not.toContainEqual([spruce])
  expect(press('Escape')).toBe(false)
})

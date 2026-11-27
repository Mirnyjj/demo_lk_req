import { cleanup, fireEvent, render, screen } from '@testing-library/vue'
import { afterEach, expect, it, vi } from 'vitest'
import AddressSearch from '../src/entities/address/ui/AddressSearch.vue'
import type { Address, AddressSuggestion } from '../src/shared/api'

const local = {
  id: 7,
  label: 'Теплогород, Маячная, 8',
  district: 'Северный',
  services: ['HEATING'],
  coordinates: [50.15, 53.19],
} satisfies Address
const another = { ...local, id: 8, label: 'Теплогород, Маячная, 10' }
const outside = {
  id: null,
  label: 'Самара, Маячная, 12',
  district: 'Северный',
  suggestion: 'signed-address',
} satisfies AddressSuggestion

function providerPending(localResults: Address[]) {
  let respond!: (response: Response) => void
  const external = new Promise<Response>((resolve) => (respond = resolve))
  let signal: AbortSignal | undefined
  vi.stubGlobal('fetch', async (path: string, options: RequestInit) => {
    const url = new URL(path, location.origin)
    if (url.pathname !== '/api/v1/public/addresses' || url.searchParams.get('q') !== 'Маячная') {
      throw new Error('Unexpected address request')
    }
    if (url.searchParams.get('include_external') !== '1') return Response.json(localResults)
    signal = options.signal ?? undefined
    return external
  })
  return { respond, getSignal: () => signal }
}

async function search() {
  const view = render(AddressSearch, { props: { modelValue: null } })
  const input = screen.getByRole('combobox')
  await fireEvent.update(input, 'Маячная')
  await vi.advanceTimersByTimeAsync(250)
  return { view, input }
}

afterEach(() => {
  cleanup()
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

it('позволяет выбрать зарегистрированный дом, пока внешний поиск ещё не ответил', async () => {
  vi.useFakeTimers()
  const external = providerPending([local])
  const { view, input } = await search()
  const option = screen.getByRole('option', { name: new RegExp(local.label) })
  expect(external.getSignal()?.aborted).toBe(false)
  await fireEvent.click(option)
  expect(view.emitted()['update:modelValue']).toContainEqual([local])
  expect(external.getSignal()?.aborted).toBe(true)
  external.respond(Response.json([local, outside]))
  await vi.advanceTimersByTimeAsync(0)
  await fireEvent.focus(input)
  expect(screen.queryByRole('listbox')).toBeNull()
})

it('дополняет список без дублей и сохраняет активный адрес при изменении порядка с сервера', async () => {
  vi.useFakeTimers()
  const third = { ...local, id: 9, label: 'Теплогород, Маячная, 11' }
  const external = providerPending([local, another, third])
  const { view, input } = await search()
  await fireEvent.keyDown(input, { key: 'ArrowDown' })
  await fireEvent.keyDown(input, { key: 'ArrowDown' })
  expect(screen.getByRole('option', { selected: true }).textContent).toContain(another.label)
  const more = Array.from({ length: 7 }, (_, index) => ({
    ...local,
    id: 20 + index,
    label: `Теплогород, Маячная, ${20 + index}`,
  }))
  external.respond(Response.json([another, outside, outside, ...more]))
  await vi.advanceTimersByTimeAsync(0)
  const options = screen.getAllByRole('option')
  expect(options).toHaveLength(10)
  expect(options[0].textContent).toContain(local.label)
  expect(options[1].textContent).toContain(another.label)
  expect(screen.getAllByRole('option', { name: new RegExp(outside.label) })).toHaveLength(1)
  expect(options[4].textContent).toContain(more[0].label)
  expect(screen.queryByRole('option', { name: new RegExp(more[6].label) })).toBeNull()
  expect(screen.getByRole('option', { selected: true })).toBe(options[1])
  await fireEvent.keyDown(input, { key: 'Enter' })
  expect(view.emitted()['update:modelValue']).toContainEqual([another])
})

it('сохраняет доступный локальный адрес при отказе внешнего поиска', async () => {
  vi.useFakeTimers()
  const external = providerPending([local])
  const { view } = await search()
  external.respond(Response.json({ code: 'ADDRESS_PROVIDER_UNAVAILABLE' }, { status: 503 }))
  await vi.advanceTimersByTimeAsync(0)
  await fireEvent.click(screen.getByRole('option', { name: new RegExp(local.label) }))
  expect(view.emitted()['update:modelValue']).toContainEqual([local])
})

it('показывает объединённый ответ после сбоя первой фазы', async () => {
  vi.useFakeTimers()
  const requested: string[] = []
  vi.stubGlobal('fetch', async (path: string) => {
    const url = new URL(path, location.origin)
    const external = url.searchParams.get('include_external') === '1'
    requested.push(external ? 'external' : 'local')
    return external ? Response.json([local, outside]) : Response.json({}, { status: 503 })
  })
  await search()
  expect(screen.getAllByRole('option')).toHaveLength(2)
  expect(requested).toEqual(['local', 'external'])
})

it('отменяет вторую фазу при очистке и игнорирует её запоздалый ответ', async () => {
  vi.useFakeTimers()
  const external = providerPending([local])
  const { input } = await search()
  expect(screen.getAllByRole('option')).toHaveLength(1)
  await fireEvent.click(screen.getByRole('button', { name: 'Очистить адрес' }))
  expect(external.getSignal()?.aborted).toBe(true)
  external.respond(Response.json([local, outside]))
  await vi.advanceTimersByTimeAsync(0)
  await fireEvent.focus(input)
  expect(input).toHaveProperty('value', '')
  expect(screen.queryByRole('listbox')).toBeNull()
})

it('показывает полную локальную выдачу без внешнего запроса', async () => {
  vi.useFakeTimers()
  const houses = Array.from({ length: 10 }, (_, index) => ({
    ...local,
    id: 20 + index,
    label: `Теплогород, Маячная, ${20 + index}`,
  }))
  const external = providerPending(houses)
  await search()
  expect(screen.getAllByRole('option')).toHaveLength(10)
  expect(external.getSignal()).toBeUndefined()
})

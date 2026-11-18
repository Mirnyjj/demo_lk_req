import { cleanup, fireEvent, render, screen } from '@testing-library/vue'
import { afterEach, expect, it, vi } from 'vitest'
import AddressSearch from '../src/features/address/AddressSearch.vue'

const beacons = {
  id: 7,
  label: 'Теплоград, Маячная, 8',
  district: 'Северный',
  services: ['HEATING'],
}
const spruce = {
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

import { cleanup, render, screen, waitFor } from '@testing-library/vue'
import { afterEach, expect, it, vi } from 'vitest'
import AddressMap from '../src/entities/address/ui/AddressMap.vue'
import { loadYandexMaps } from '../src/shared/lib/yandex-map/loader'

vi.mock(import('../src/shared/lib/yandex-map/loader'), async (original) => ({
  ...(await original()),
  loadYandexMaps: vi.fn(),
}))

const house = {
  id: 7,
  label: 'Самара, ул. Авроры, 7',
  district: 'Советский',
  services: [],
  coordinates: [50.192764, 53.178596] as [number, number],
}

afterEach(cleanup)

it('передаёт долготу и широту выбранного дома маркеру и удаляет карту при уходе', async () => {
  const locations: unknown[] = []
  const coordinates: unknown[] = []
  const destroy = vi.fn()
  const api = {
    YMap: class {
      constructor(_element: HTMLElement, props: { location: unknown }) {
        locations.push(props.location)
      }
      addChild() {
        return this
      }
      destroy = destroy
    },
    YMapDefaultSchemeLayer: class {},
    YMapDefaultFeaturesLayer: class {},
    YMapMarker: class {
      constructor(props: { coordinates: unknown }) {
        coordinates.push(props.coordinates)
      }
    },
  }
  vi.mocked(loadYandexMaps).mockResolvedValue(api as never)
  const view = render(AddressMap, { props: { address: house } })
  await waitFor(() => expect(coordinates).toEqual([[50.192764, 53.178596]]))
  expect(locations).toEqual([{ center: [50.192764, 53.178596], zoom: 16 }])
  view.unmount()
  expect(destroy).toHaveBeenCalledOnce()
})

it('показывает локальную карту и сохраняет координаты при отказе провайдера', async () => {
  vi.mocked(loadYandexMaps).mockRejectedValue(new Error('provider unavailable'))
  render(AddressMap, { props: { address: house } })
  await waitFor(() => {
    expect(screen.getByRole('img', { name: house.label }).closest('.leaflet-container')).toBeTruthy()
  })
})

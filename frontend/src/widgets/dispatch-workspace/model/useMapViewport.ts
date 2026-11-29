import { onBeforeUnmount, onMounted, ref, shallowRef, type Ref } from 'vue'
import type { Bbox } from '@/shared/api'
import { loadYandexMaps } from '@/shared/lib'
import { createLocalViewport, type MapViewport } from '../lib/mapViewport'
import { createYandexViewport } from '../lib/yandexViewport'

export function useMapViewport(element: Ref<HTMLElement | undefined>, city: () => Bbox) {
  const viewport = shallowRef<MapViewport>()
  const bounds = ref<Bbox>()
  const provider = ref<'loading' | 'local' | 'yandex'>('loading')
  const yandexUnavailable = ref(false)
  let generation = 0

  function updateBounds(extent: Bbox) {
    if (bounds.value?.every((value, index) => Math.abs(value - extent[index]) < 0.000001)) return
    bounds.value = extent
  }

  function showLocal() {
    generation++
    if (!element.value) return
    if (provider.value === 'yandex' || !viewport.value) {
      const extent = bounds.value || city()
      viewport.value?.destroy()
      viewport.value = createLocalViewport(element.value, extent, updateBounds)
    }
    provider.value = 'local'
  }

  async function showYandex() {
    const version = ++generation
    provider.value = 'loading'
    yandexUnavailable.value = false
    try {
      const api = await loadYandexMaps()
      if (!element.value || version !== generation) return
      if (!api) return showLocal()
      const extent = bounds.value || city()
      viewport.value?.destroy()
      viewport.value = undefined
      viewport.value = createYandexViewport(api, element.value, extent, updateBounds)
      provider.value = 'yandex'
    } catch {
      if (version === generation) {
        showLocal()
        yandexUnavailable.value = true
      }
    }
  }

  onMounted(() => {
    showLocal()
    void showYandex()
    window.addEventListener('offline', showLocal)
  })
  onBeforeUnmount(() => {
    generation++
    window.removeEventListener('offline', showLocal)
    viewport.value?.destroy()
  })
  return { viewport, bounds, provider, yandexUnavailable, showLocal, showYandex }
}

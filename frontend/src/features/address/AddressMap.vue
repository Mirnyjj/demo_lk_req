<script setup lang="ts">
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import { ref, watch } from 'vue'
import type { Address } from '../../shared/publicApi'
import { createYandexMap, loadYandexMaps } from '../../shared/yandexMap'

const props = defineProps<{ address: Address | null }>()
const container = ref<HTMLElement>()
const local = ref(false)

watch(
  [container, () => props.address],
  async ([element, address], _, onCleanup) => {
    const point = address?.coordinates
    if (!element || !point) return
    local.value = false
    let active = true
    let destroy: (() => void) | undefined
    onCleanup(() => {
      active = false
      destroy?.()
    })
    try {
      const api = await loadYandexMaps()
      if (!active) return
      if (api) {
        const map = createYandexMap(api, element, {
          location: { center: point, zoom: 16 },
          behaviors: ['drag', 'pinchZoom', 'dblClick'],
        })
        destroy = () => map.destroy()
        const pin = document.createElement('span')
        pin.className = 'address-pin'
        pin.title = address.label
        pin.setAttribute('role', 'img')
        pin.setAttribute('aria-label', address.label)
        map.addChild(new api.YMapMarker({ coordinates: point }, pin))
        return
      }
    } catch {
      if (!active) return
      destroy?.()
    }
    const position: L.LatLngTuple = [point[1], point[0]]
    const map = L.map(element, { zoomControl: false, attributionControl: false }).setView(position, 16)
    destroy = () => map.remove()
    const marker = L.marker(position, {
      icon: L.divIcon({ className: 'address-pin', iconSize: [18, 18], iconAnchor: [9, 9] }),
      keyboard: false,
    }).addTo(map)
    marker.getElement()?.setAttribute('role', 'img')
    marker.getElement()?.setAttribute('aria-label', address.label)
    local.value = true
  },
  { flush: 'post' },
)
</script>

<template>
  <figure v-if="address?.coordinates" class="address-map">
    <div ref="container" class="address-map-canvas" aria-label="Местоположение дома"></div>
    <figcaption v-if="local" class="muted">
      Яндекс Карты недоступны. Схема без подложки · {{ address.coordinates[1].toFixed(6) }},
      {{ address.coordinates[0].toFixed(6) }}
    </figcaption>
  </figure>
</template>

<style scoped>
.address-map {
  margin: 0;
}

.address-map-canvas {
  height: 15rem;
  overflow: hidden;
  border-radius: 0.75rem;
  background: #ecf0f2;
}

.address-map :deep(.address-pin) {
  display: block;
  width: 1.125rem;
  height: 1.125rem;
  border: 2px solid white;
  border-radius: 50%;
  background: #df5b2a;
  box-shadow: 0 2px 8px #202b4666;
}

.address-map :deep(ymaps .address-pin) {
  transform: translate(-50%, -50%);
}
</style>

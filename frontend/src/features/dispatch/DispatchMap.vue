<script setup lang="ts">
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import '../../styles/map.css'
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { getMap } from '../../shared/dispatchApi'
import type { Bbox, Filters, Queue } from '../../shared/dispatchTypes'
import { ApiError } from '../../shared/http'
import { drawLayers, layerColors, layerNames, type MapItem } from './mapLayers'
import { useStaff } from './useStaff'

const props = defineProps<{
  view: Queue
  filters: Filters
  bbox: Bbox
  revision: number
}>()
const emit = defineEmits<{ select: [item: MapItem] }>()
const container = ref<HTMLElement>()
const bounds = ref<Bbox>()
const items = ref<MapItem[]>([])
const error = ref('')
const loading = ref(false)
const staff = useStaff()
let map: L.Map | undefined
let group: L.LayerGroup | undefined
let resize: ResizeObserver | undefined

function updateBounds() {
  const extent = map?.getBounds()
  if (extent?.isValid()) {
    bounds.value = [
      Math.max(-180, extent.getWest()),
      Math.max(-90, extent.getSouth()),
      Math.min(180, extent.getEast()),
      Math.min(90, extent.getNorth()),
    ]
  }
}

function resetBounds() {
  const [west, south, east, north] = props.bbox
  map?.fitBounds(
    [
      [south, west],
      [north, east],
    ],
    { padding: [12, 12], maxZoom: 15, animate: false },
  )
  updateBounds()
}

onMounted(() => {
  if (!container.value) return
  map = L.map(container.value, {
    zoomControl: false,
    minZoom: 2,
    maxZoom: 20,
    attributionControl: false,
    worldCopyJump: true,
  })
  map.setMaxBounds([
    [-85, -180],
    [85, 180],
  ])
  map.on('moveend', updateBounds)
  resetBounds()
  resize = new ResizeObserver(() => map?.invalidateSize())
  resize.observe(container.value)
})

watch(
  [bounds, () => props.view, () => JSON.stringify(props.filters), () => props.revision],
  async ([extent, view, filters], previous, onCleanup) => {
    if (!extent || !map) return
    if (extent !== previous[0] || view !== previous[1] || filters !== previous[2]) {
      group?.remove()
      items.value = []
    }
    const controller = new AbortController()
    onCleanup(() => controller.abort())
    loading.value = true
    error.value = ''
    try {
      const data = await getMap(view, props.filters, extent, controller.signal)
      group?.remove()
      const drawn = drawLayers(map, data, (item) => emit('select', item))
      group = drawn.group
      items.value = drawn.items
    } catch (cause) {
      if (controller.signal.aborted) return
      group?.remove()
      items.value = []
      error.value =
        cause instanceof ApiError && cause.payload.code === 'MAP_TOO_DENSE'
          ? 'Слишком много объектов. Приблизьте карту.'
          : staff.handleError(cause)
    } finally {
      if (!controller.signal.aborted) loading.value = false
    }
  },
)

onBeforeUnmount(() => {
  resize?.disconnect()
  map?.remove()
})
</script>

<template>
  <section class="panel map-panel" aria-label="Карта обслуживания">
    <h2>Карта обслуживания</h2>
    <div class="map-frame">
      <div ref="container" class="local-map" aria-label="Карта зон и адресов"></div>
      <div class="map-controls">
        <button type="button" class="icon-button" aria-label="Приблизить карту" @click="map?.zoomIn()">
          +
        </button>
        <button type="button" class="icon-button" aria-label="Отдалить карту" @click="map?.zoomOut()">
          −
        </button>
        <button type="button" class="button quiet" @click="resetBounds">Весь город</button>
      </div>
    </div>
    <p v-if="loading && !items.length" role="status" class="muted">Загружаем объекты…</p>
    <p v-if="error" role="alert" class="notice error">{{ error }}</p>
    <ul class="map-legend" aria-label="Легенда карты">
      <li v-for="(label, key) in layerNames" :key="key">
        <span class="map-swatch" :class="'swatch-' + key" :style="{ '--swatch': layerColors[key] }"></span
        >{{ label }}
      </li>
    </ul>
    <details>
      <summary>Объекты на карте ({{ items.length }})</summary>
      <p v-if="!items.length && !loading" class="muted">Нет объектов в выбранной области.</p>
      <ul v-else class="map-items">
        <li v-for="item in items" :key="item.key">
          <button v-if="item.id && item.type" class="table-link" type="button" @click="emit('select', item)">
            {{ item.label }}
          </button>
          <strong v-else>{{ item.label }}</strong>
          <small>{{ item.description }}</small>
        </li>
      </ul>
    </details>
  </section>
</template>

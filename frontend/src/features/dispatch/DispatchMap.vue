<script setup lang="ts">
import 'leaflet/dist/leaflet.css'
import '../../styles/map.css'
import './mapMarkers.css'
import { ref, watch } from 'vue'
import { getMap } from '../../shared/dispatchApi'
import type { Bbox, Filters, Queue } from '../../shared/dispatchTypes'
import { ApiError } from '../../shared/http'
import { layerColors, layerNames, type MapItem } from './mapLayers'
import { useMapViewport } from './useMapViewport'
import { useStaff } from './useStaff'

const props = defineProps<{
  view: Queue
  filters: Filters
  bbox: Bbox
  revision: number
}>()
const emit = defineEmits<{ select: [item: MapItem] }>()
const container = ref<HTMLElement>()
const items = ref<MapItem[]>([])
const error = ref('')
const loading = ref(false)
const staff = useStaff()
const { viewport, bounds, provider, showLocal, showYandex } = useMapViewport(container, () => props.bbox)

watch(
  [bounds, () => props.view, () => JSON.stringify(props.filters), viewport, () => props.revision],
  async ([extent, view, filters, map], previous, onCleanup) => {
    if (!extent || !map) return
    if (extent !== previous[0] || view !== previous[1] || filters !== previous[2] || map !== previous[3]) {
      map.clear()
      items.value = []
    }
    const controller = new AbortController()
    onCleanup(() => controller.abort())
    loading.value = true
    error.value = ''
    try {
      const data = await getMap(view, props.filters, extent, controller.signal)
      if (controller.signal.aborted || viewport.value !== map) return
      items.value = map.draw(data, (item) => emit('select', item))
    } catch (cause) {
      if (controller.signal.aborted || viewport.value !== map) return
      map.clear()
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
</script>

<template>
  <section class="panel map-panel" aria-label="Карта обслуживания">
    <h2>Карта обслуживания</h2>
    <div class="map-frame">
      <div ref="container" class="local-map" aria-label="Карта зон и адресов"></div>
      <div class="map-controls">
        <button type="button" class="icon-button" aria-label="Приблизить карту" @click="viewport?.zoomBy(1)">
          +
        </button>
        <button type="button" class="icon-button" aria-label="Отдалить карту" @click="viewport?.zoomBy(-1)">
          −
        </button>
        <button type="button" class="button quiet" @click="viewport?.fit(bbox)">Весь город</button>
      </div>
    </div>
    <button v-if="provider === 'yandex'" type="button" class="table-link map-mode" @click="showLocal">
      Переключить на локальную схему
    </button>
    <button v-else-if="provider === 'local'" type="button" class="table-link map-mode" @click="showYandex">
      Локальная схема · Загрузить Яндекс Карты
    </button>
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

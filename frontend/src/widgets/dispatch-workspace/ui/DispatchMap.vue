<script setup lang="ts">
import 'leaflet/dist/leaflet.css'
import './styles/map.css'
import { ref, shallowRef, watch } from 'vue'
import {
  getMap,
  type Bbox,
  type Filters,
  type HeatmapFeature,
  type MapData,
  type Queue,
  ApiError,
} from '@/shared/api'

import { heatGradient } from '../lib/heatmap'
import { useMapViewport } from '../model/useMapViewport'
import { useStaff } from '@/entities/session'

const props = defineProps<{
  view: Queue
  filters: Filters
  bbox: Bbox
  revision: number
}>()
const emit = defineEmits<{ select: [view: Queue, id: string] }>()
const container = ref<HTMLElement>()
const features = shallowRef<HeatmapFeature[]>([])
const scale = ref<MapData['scale']>()
const error = ref('')
const loading = ref(false)
const staff = useStaff()
const { viewport, bounds, provider, yandexUnavailable, showLocal, showYandex } = useMapViewport(
  container,
  () => props.bbox,
)

function open({ incident_ids, report_ids }: HeatmapFeature['properties']) {
  if (props.view === 'reports' && report_ids.length) emit('select', 'reports', report_ids[0])
  else if (incident_ids.length) emit('select', 'incidents', incident_ids[0])
  else if (report_ids.length) emit('select', 'reports', report_ids[0])
}

watch(
  [bounds, () => props.view, () => JSON.stringify(props.filters), viewport, () => props.revision],
  async ([extent, view, filters, map], previous, onCleanup) => {
    if (!extent || !map) return
    if (view !== previous[1] || filters !== previous[2] || map !== previous[3]) {
      map.clear()
      features.value = []
    }
    const controller = new AbortController()
    onCleanup(() => controller.abort())
    loading.value = true
    error.value = ''
    try {
      const data = await getMap(view, props.filters, extent, controller.signal)
      if (controller.signal.aborted || viewport.value !== map) return
      map.draw(data.layers.heatmap.features)
      features.value = data.layers.heatmap.features
      scale.value = data.scale
    } catch (cause) {
      if (controller.signal.aborted || viewport.value !== map) return
      map.clear()
      features.value = []
      error.value =
        cause instanceof ApiError && cause.payload.code === 'MAP_TOO_DENSE'
          ? 'Слишком много домов. Приблизьте карту.'
          : staff.handleError(cause)
    } finally {
      if (!controller.signal.aborted) loading.value = false
    }
  },
)
</script>

<template>
  <section class="panel map-panel" aria-label="Тепловая карта обращений">
    <h2>Тепловая карта обращений</h2>
    <div class="map-frame">
      <div ref="container" class="local-map"></div>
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
    <p v-if="yandexUnavailable" role="status" class="notice warning">
      Яндекс Карты недоступны. Открыта локальная схема.
    </p>
    <p v-if="loading && !features.length" role="status" class="muted">Загружаем карту…</p>
    <p v-if="error" role="alert" class="notice error">{{ error }}</p>
    <div v-if="scale && !error" class="map-legend">
      <span>{{ scale.min }}</span>
      <span class="map-gradient" :style="{ background: heatGradient }" aria-hidden="true"></span>
      <span>{{ scale.max }}+ активных обращений</span>
    </div>
    <details>
      <summary>Дома на карте ({{ features.length }})</summary>
      <p v-if="!features.length && !loading && !error" class="muted">Нет домов в выбранной области.</p>
      <ul v-else class="map-items">
        <li v-for="{ properties } in features" :key="properties.building_id">
          <button
            v-if="properties.incident_ids.length || properties.report_ids.length"
            class="table-link"
            type="button"
            @click="open(properties)"
          >
            {{ properties.label }}
          </button>
          <strong v-else>{{ properties.label }}</strong>
          <small>Активных обращений: {{ properties.report_count }}</small>
        </li>
      </ul>
    </details>
  </section>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import type { Catalog, Filters, View } from '../../shared/dispatchTypes'
import { services } from '../../shared/labels'
import { queueStates, stateLabel } from './queueLabels'

const props = defineProps<{ view: View; catalog: Catalog | null }>()
const filters = defineModel<Filters>({ required: true })
const zones = computed(() =>
  props.catalog?.zones.filter(
    (zone) => !filters.value.district_id || String(zone.district_id) === filters.value.district_id,
  ),
)
function set<K extends keyof Filters>(key: K, value: Filters[K]) {
  filters.value = {
    ...filters.value,
    [key]: value,
    ...(key === 'district_id' ? { zone_id: '' } : {}),
  }
}
function reset() {
  filters.value = {
    state: props.view === 'incidents' ? 'OPEN' : '',
    service: '',
    priority: '',
    district_id: '',
    zone_id: '',
    created_from: '',
    created_to: '',
  }
}
</script>

<template>
  <fieldset class="filters">
    <legend class="sr-only">Фильтры очереди</legend>
    <div class="field">
      <label for="filter-state">Статус</label>
      <select
        id="filter-state"
        :value="filters.state"
        @change="set('state', ($event.target as HTMLSelectElement).value)"
      >
        <option value="">Все статусы</option>
        <option v-for="item in queueStates[view]" :key="item" :value="item">
          {{ stateLabel(item) }}
        </option>
      </select>
    </div>
    <div class="field">
      <label for="filter-service">Услуга</label>
      <select
        id="filter-service"
        :value="filters.service"
        @change="set('service', ($event.target as HTMLSelectElement).value)"
      >
        <option value="">Все услуги</option>
        <option v-for="(label, key) in services" :key="key" :value="key">
          {{ label }}
        </option>
      </select>
    </div>
    <template v-if="view !== 'repairs'">
      <div class="field">
        <label for="filter-district">Район</label>
        <select
          id="filter-district"
          :value="filters.district_id"
          @change="set('district_id', ($event.target as HTMLSelectElement).value)"
        >
          <option value="">Все районы</option>
          <option v-for="item in catalog?.districts" :key="item.id" :value="item.id">
            {{ item.name }}
          </option>
        </select>
      </div>
      <div class="field">
        <label for="filter-zone">Зона</label>
        <select
          id="filter-zone"
          :value="filters.zone_id"
          @change="set('zone_id', ($event.target as HTMLSelectElement).value)"
        >
          <option value="">Все зоны</option>
          <option v-for="item in zones" :key="item.id" :value="item.id">
            {{ item.code }}
          </option>
        </select>
      </div>
      <div class="field">
        <label for="filter-priority">Приоритет</label>
        <select
          id="filter-priority"
          :value="filters.priority"
          @change="set('priority', ($event.target as HTMLSelectElement).value)"
        >
          <option value="">Все приоритеты</option>
          <option v-for="item in ['P1', 'P2', 'P3']" :key="item">
            {{ item }}
          </option>
        </select>
      </div>
      <div class="field">
        <label for="filter-start">Период с (Самара)</label>
        <input
          id="filter-start"
          type="datetime-local"
          :value="filters.created_from"
          @change="set('created_from', ($event.target as HTMLInputElement).value)"
        />
      </div>
      <div class="field">
        <label for="filter-end">Период до (Самара)</label>
        <input
          id="filter-end"
          type="datetime-local"
          :value="filters.created_to"
          @change="set('created_to', ($event.target as HTMLInputElement).value)"
        />
      </div>
    </template>
    <button class="button quiet" type="button" @click="reset">Сбросить фильтры</button>
  </fieldset>
</template>

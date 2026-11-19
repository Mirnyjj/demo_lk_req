<script setup lang="ts">
import { computed } from 'vue'
import AppSelect from '../../components/AppSelect.vue'
import { serviceOptions } from '../../lib/selectOptions'
import type { Catalog, Filters, View } from '../../shared/dispatchTypes'
import { queueStates, stateLabel } from './queueLabels'

const props = defineProps<{ view: View; catalog: Catalog | null }>()
const filters = defineModel<Filters>({ required: true })
const zones = computed(
  () =>
    props.catalog?.zones.filter(
      (zone) => !filters.value.district_id || String(zone.district_id) === filters.value.district_id,
    ) ?? [],
)
const states = computed(() => [
  { value: '', label: 'Все статусы' },
  ...queueStates[props.view].map((value) => ({ value, label: stateLabel(value) })),
])
const services = [{ value: '', label: 'Все услуги' }, ...serviceOptions]
const priorities = [
  { value: '', label: 'Все приоритеты' },
  ...['P1', 'P2', 'P3'].map((value) => ({ value, label: value })),
]
const districts = computed(() => [
  { value: '', label: 'Все районы' },
  ...(props.catalog?.districts ?? []).map(({ id, name }) => ({ value: String(id), label: name })),
])
const zoneOptions = computed(() => [
  { value: '', label: 'Все зоны' },
  ...zones.value.map(({ id, code }) => ({ value: String(id), label: code })),
])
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
      <AppSelect
        id="filter-state"
        :options="states"
        :model-value="filters.state"
        @update:model-value="set('state', $event)"
      />
    </div>
    <div class="field">
      <label for="filter-service">Услуга</label>
      <AppSelect
        id="filter-service"
        :options="services"
        :model-value="filters.service"
        @update:model-value="set('service', $event)"
      />
    </div>
    <template v-if="view !== 'repairs'">
      <div class="field">
        <label for="filter-district">Район</label>
        <AppSelect
          id="filter-district"
          :options="districts"
          :model-value="filters.district_id"
          @update:model-value="set('district_id', $event)"
        />
      </div>
      <div class="field">
        <label for="filter-zone">Зона</label>
        <AppSelect
          id="filter-zone"
          :options="zoneOptions"
          :model-value="filters.zone_id"
          @update:model-value="set('zone_id', $event)"
        />
      </div>
      <div class="field">
        <label for="filter-priority">Приоритет</label>
        <AppSelect
          id="filter-priority"
          :options="priorities"
          :model-value="filters.priority"
          @update:model-value="set('priority', $event)"
        />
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

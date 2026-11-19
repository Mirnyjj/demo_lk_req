<script setup lang="ts">
import { defineAsyncComponent } from 'vue'
import BuildingManager from './BuildingManager.vue'
import DetailsDialog from './DetailsDialog.vue'
import ManualIncident from './ManualIncident.vue'
import QueueFilters from './QueueFilters.vue'
import QueueTable from './QueueTable.vue'
import WorkspaceHeader from './WorkspaceHeader.vue'
import { useWorkspace } from './useWorkspace'

const DispatchMap = defineAsyncComponent(() => import('./DispatchMap.vue'))
const tabs = { incidents: 'Инциденты', reports: 'Сигналы', repairs: 'Ремонты' }
const {
  filters,
  page,
  listing,
  error,
  loading,
  view,
  revision,
  refresh,
  connected,
  selection,
  creating,
  checked,
  showMap,
  mapView,
  detail,
  detailLoading,
  detailError,
  catalog,
  catalogError,
  select,
  openRow,
  openMap,
  repairSaved,
  close,
  toggle,
  incidentCreated,
} = useWorkspace()
</script>

<template>
  <section class="page-container dispatch-workspace">
    <WorkspaceHeader :connected="connected" />
    <BuildingManager :catalog="catalog" @saved="refresh" />
    <nav class="queue-nav" aria-label="Очереди диспетчера">
      <button
        v-for="(label, key) in tabs"
        :key="key"
        type="button"
        :aria-current="view === key ? 'page' : undefined"
        @click="view = key"
      >
        {{ label }}
      </button>
    </nav>
    <div class="workspace-grid" :class="{ 'map-visible': showMap && mapView && catalog }">
      <section class="panel queue-panel" :aria-label="tabs[view]">
        <header class="queue-header">
          <div class="queue-heading">
            <h2>{{ tabs[view] }}</h2>
            <span v-if="listing" class="pill">{{ listing.count }}</span>
          </div>
          <div class="actions">
            <button v-if="view === 'repairs'" class="button primary" type="button" @click="creating = true">
              Новый ремонт
            </button>
            <button
              v-else
              class="button secondary"
              type="button"
              :aria-expanded="showMap"
              @click="showMap = !showMap"
            >
              {{ showMap ? 'Скрыть карту' : 'Карта' }}
            </button>
            <button class="button quiet" type="button" @click="refresh">Обновить</button>
          </div>
        </header>
        <p v-if="catalogError && view !== 'repairs'" class="muted" role="status">
          Не удалось загрузить районы и зоны. {{ catalogError }}
        </p>
        <details class="filter-panel">
          <summary>Фильтры очереди <span>Статус, услуга и период</span></summary>
          <QueueFilters
            :model-value="filters"
            :view="view"
            :catalog="catalog"
            @update:model-value="Object.assign(filters, $event)"
          />
        </details>
        <ManualIncident
          v-if="view === 'reports'"
          :reports="checked"
          @clear="checked = []"
          @created="incidentCreated"
          @refresh="refresh"
        />
        <p v-if="error" class="notice error" role="alert">{{ error }}</p>
        <p v-if="loading && !listing" class="queue-empty" role="status">Загружаем данные…</p>
        <QueueTable
          v-if="listing?.results.length"
          :view="view"
          :rows="listing.results"
          :selected="selection?.id"
          :checked="checked"
          @select="openRow"
          @toggle="toggle"
        />
        <p v-else-if="listing && !error" class="queue-empty" role="status">
          По выбранным фильтрам записей нет.
        </p>
        <div v-if="listing && (listing.next || listing.previous)" class="actions pagination">
          <button
            class="button secondary"
            type="button"
            :disabled="!listing.previous || loading"
            @click="page--"
          >
            Назад
          </button>
          <span>Страница {{ page }}</span>
          <button class="button secondary" type="button" :disabled="!listing.next || loading" @click="page++">
            Далее
          </button>
        </div>
      </section>
      <DispatchMap
        v-if="showMap && catalog && mapView"
        :view="mapView"
        :filters="filters"
        :bbox="catalog.bbox"
        :revision="revision"
        @select="openMap"
      />
    </div>
    <DetailsDialog
      :open="!!selection || creating"
      :detail="detail"
      :creating="creating"
      :loading="detailLoading"
      :error="detailError"
      @close="close"
      @refresh="refresh"
      @select="select"
      @saved="repairSaved"
    />
  </section>
</template>

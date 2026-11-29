<script setup lang="ts">
import { computed, toRef } from 'vue'
import { AppSelect } from '@/shared/ui'
import { serviceLabel } from '@/entities/service'
import type { Repair } from '@/shared/api'
import { AddressSearch } from '@/entities/address'
import { stateLabel, stateStyle } from '@/entities/dispatch-record'
import { useRepairForm } from '../model/repairForm'
import RepairSummary from './RepairSummary.vue'
const props = defineProps<{ repair: Repair | null }>()
const emit = defineEmits<{ refresh: []; saved: [repair: Repair] }>()
const {
  draft,
  buildings,
  address,
  availableServices,
  addressIssue,
  canSave,
  editing,
  options,
  version,
  error,
  busy,
  submit,
  start,
  cancel,
  reprocess,
} = useRepairForm(
  toRef(props, 'repair'),
  () => emit('refresh'),
  (item) => emit('saved', item),
)
const repairTypes = [
  { value: 'PLANNED', label: 'Плановый' },
  { value: 'EMERGENCY', label: 'Аварийный' },
] as const
const states = computed(() => options.value.map((value) => ({ value, label: stateLabel(value) })))
</script>
<template>
  <div class="stack">
    <div>
      <span v-if="repair" class="pill" :class="stateStyle(repair.status)">{{
        stateLabel(repair.status)
      }}</span>
      <h2>{{ repair ? repair.description || 'Ремонт' : 'Новый ремонт' }}</h2>
    </div>
    <RepairSummary
      v-if="repair && !editing"
      :repair="repair"
      :busy="busy"
      @edit="start"
      @reprocess="reprocess"
    />
    <form v-else class="stack" @submit.prevent="submit">
      <p v-if="repair && version !== repair.version" class="notice warning" role="alert">
        Запись изменилась. Отмените редактирование, чтобы открыть её текущую версию.
      </p>
      <section class="detail-section">
        <h3>Затронутые дома</h3>
        <AddressSearch v-model="address" label="Добавить дом" :disabled="busy" catalog-only />
        <small v-if="addressIssue" class="text-danger" role="status">{{ addressIssue }}</small>
        <ul v-if="buildings.length" class="address-list">
          <li v-for="building in buildings" :key="building.id">
            <span>
              {{ building.label }}<br /><small>{{ building.services.map(serviceLabel).join(', ') }}</small>
            </span>
            <button
              type="button"
              class="button quiet"
              :disabled="busy"
              :aria-label="'Убрать ' + building.label"
              @click="buildings = buildings.filter(({ id }) => id !== building.id)"
            >
              Убрать
            </button>
          </li>
        </ul>
      </section>
      <div class="form-grid">
        <label class="field">
          Услуга
          <AppSelect
            v-model="draft.service"
            :options="availableServices"
            :disabled="busy || !availableServices.length"
            :placeholder="buildings.length ? 'Выберите общую услугу' : 'Сначала добавьте дом'"
            aria-label="Услуга"
            required
          />
        </label>
        <label class="field">
          Тип
          <AppSelect v-model="draft.type" :options="repairTypes" :disabled="busy" aria-label="Тип" />
        </label>
        <label class="field">
          Статус
          <AppSelect v-model="draft.status" :options="states" :disabled="busy" aria-label="Статус" />
        </label>
        <label class="field">
          Источник сведений
          <input v-model="draft.source" maxlength="500" required :disabled="busy" />
        </label>
        <label class="field"
          >Плановое начало (Самара)
          <input
            v-model="draft.planned_start"
            type="datetime-local"
            :required="draft.status === 'SCHEDULED'"
            :disabled="busy"
          />
        </label>
        <label class="field"
          >Ожидаемое восстановление (Самара)
          <input v-model="draft.eta" type="datetime-local" :disabled="busy" />
        </label>
        <label v-if="draft.status === 'COMPLETED'" class="field"
          >Фактическое завершение (Самара)
          <input
            v-model="draft.actual_completed_at"
            type="datetime-local"
            step="0.001"
            required
            :disabled="busy"
          />
        </label>
      </div>
      <label class="field"
        >Публичное описание
        <textarea v-model="draft.description" rows="3" maxlength="1000" required :disabled="busy" />
      </label>
      <div class="actions">
        <button class="button primary" type="submit" :disabled="!canSave">
          {{ repair ? 'Сохранить изменения' : 'Создать черновик' }}
        </button>
        <button v-if="repair" class="button quiet" type="button" :disabled="busy" @click="cancel">
          Отмена
        </button>
      </div>
    </form>
    <p v-if="error" class="notice error" role="alert">{{ error }}</p>
  </div>
</template>

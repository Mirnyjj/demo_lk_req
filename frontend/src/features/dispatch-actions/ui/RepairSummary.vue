<script setup lang="ts">
import type { Repair } from '@/shared/api'
import { cityTime } from '@/shared/lib'
import { serviceLabel } from '@/entities/service'

defineProps<{ repair: Repair; busy: boolean }>()
const emit = defineEmits<{ edit: []; reprocess: [] }>()
</script>

<template>
  <dl class="facts-grid">
    <div>
      <dt>Услуга</dt>
      <dd>{{ serviceLabel(repair.service) }}</dd>
    </div>
    <div>
      <dt>Тип</dt>
      <dd>{{ repair.type === 'EMERGENCY' ? 'Аварийный' : 'Плановый' }}</dd>
    </div>
    <div>
      <dt>Плановое начало</dt>
      <dd>{{ cityTime(repair.planned_start) }}</dd>
    </div>
    <div>
      <dt>Ожидаемое восстановление</dt>
      <dd>{{ cityTime(repair.eta) }}</dd>
    </div>
    <div>
      <dt>Фактическое завершение</dt>
      <dd>{{ cityTime(repair.actual_completed_at) }}</dd>
    </div>
    <div>
      <dt>Обновлено (Самара)</dt>
      <dd>{{ cityTime(repair.updated_at) }}</dd>
    </div>
    <div>
      <dt>Источник</dt>
      <dd>{{ repair.source || 'Не указан' }}</dd>
    </div>
  </dl>
  <section class="detail-section">
    <h3>Затронутые дома</h3>
    <p v-if="!repair.buildings.length" class="muted">Адреса ещё не указаны.</p>
    <ul v-else>
      <li v-for="building in repair.buildings" :key="building.id">{{ building.label }}</li>
    </ul>
  </section>
  <p v-if="repair.processing_failed_version === repair.version" class="notice warning">
    Обработка этой версии завершилась ошибкой.
  </p>
  <div class="actions">
    <button
      v-if="!['COMPLETED', 'CANCELLED'].includes(repair.status)"
      type="button"
      class="button primary"
      @click="emit('edit')"
    >
      Изменить данные и статус
    </button>
    <button
      v-if="repair.processing_failed_version === repair.version"
      type="button"
      class="button secondary"
      :disabled="busy"
      @click="emit('reprocess')"
    >
      Повторить обработку
    </button>
  </div>
</template>

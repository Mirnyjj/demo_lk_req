<script setup lang="ts">
import { computed } from 'vue'
import type { Report } from '@/shared/api'
import { cityTime } from '@/shared/lib'
import { serviceLabel } from '@/entities/service'
import HistoryPanel from './HistoryPanel.vue'
import { reasonLabel, stateLabel, stateStyle } from '@/entities/dispatch-record'
import { ReportActions } from '@/features/dispatch-actions'

const props = defineProps<{ report: Report }>()
const emit = defineEmits<{
  refresh: []
  incident: [id: string]
  repair: [id: string]
}>()
const finalized = computed(
  () =>
    ['REPAIR_COMPLETED', 'INCIDENT_RESOLVED'].includes(props.report.state) ||
    !!props.report.cluster_excluded_reason,
)
</script>

<template>
  <div class="stack">
    <div>
      <span class="pill" :class="stateStyle(report.state)">{{ stateLabel(report.state) }}</span>
      <h2>{{ report.address }}</h2>
      <p class="muted">Сигнал от {{ cityTime(report.received_at) }} (Самара)</p>
    </div>
    <section class="detail-section">
      <h3>Описание жителя</h3>
      <p class="report-text">{{ report.description || 'Текст недоступен.' }}</p>
    </section>
    <dl class="facts-grid">
      <div>
        <dt>Определённая услуга</dt>
        <dd>{{ serviceLabel(report.service) }}</dd>
      </div>
      <div>
        <dt>Услуга в форме</dt>
        <dd>
          {{ report.explicit_service ? serviceLabel(report.explicit_service) : 'Не указана' }}
        </dd>
      </div>
      <div>
        <dt>Зона</dt>
        <dd>{{ report.zone || 'Уточняется' }}</dd>
      </div>
      <div>
        <dt>Источник классификации</dt>
        <dd>
          {{ report.classification_source ? reasonLabel(report.classification_source) : 'Уточняется' }}
        </dd>
      </div>
      <div>
        <dt>Симптом</dt>
        <dd>{{ reasonLabel(report.symptom) }}</dd>
      </div>
      <div>
        <dt>Ревизия обработки</dt>
        <dd>
          {{ report.processed_revision ?? '–' }} /
          {{ report.processing_revision }}
        </dd>
      </div>
    </dl>
    <p v-if="report.service_mismatch" class="notice warning">
      Услуга в форме и описание расходятся.
      {{ report.service_choice_confirmed ? 'Житель подтвердил свой выбор.' : '' }}
    </p>
    <p v-if="report.processing_reason" class="muted">
      {{ reasonLabel(report.processing_reason) }}
    </p>
    <section class="detail-section">
      <h3>Связи</h3>
      <p v-if="!report.incident_id && !report.matched_repair_id && !report.completed_repair_id" class="muted">
        Текущих связей нет.
      </p>
      <div class="actions">
        <button
          v-if="report.incident_id"
          class="button secondary"
          type="button"
          @click="emit('incident', report.incident_id)"
        >
          Открыть инцидент
        </button>
        <button
          v-if="report.matched_repair_id"
          class="button secondary"
          type="button"
          @click="emit('repair', report.matched_repair_id)"
        >
          Открыть ремонт
        </button>
        <button
          v-if="report.completed_repair_id"
          class="button secondary"
          type="button"
          @click="emit('repair', report.completed_repair_id)"
        >
          Открыть завершённый ремонт
        </button>
      </div>
    </section>
    <ReportActions v-if="!finalized" :report="report" @refresh="emit('refresh')" />
    <HistoryPanel :audit="report.audit" :memberships="report.memberships" />
  </div>
</template>

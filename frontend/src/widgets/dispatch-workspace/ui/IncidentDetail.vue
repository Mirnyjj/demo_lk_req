<script setup lang="ts">
import type { Incident } from '@/shared/api'
import { cityTime } from '@/shared/lib'
import { serviceLabel } from '@/entities/service'
import HistoryPanel from './HistoryPanel.vue'
import { IncidentOperations } from '@/features/dispatch-actions'
import { reasonLabel, stateLabel, stateStyle } from '@/entities/dispatch-record'

defineProps<{ incident: Incident }>()
const emit = defineEmits<{
  refresh: []
  incident: [id: string]
  repair: [id: string]
}>()
</script>

<template>
  <div class="stack">
    <div>
      <div class="actions">
        <span class="pill warning">{{ incident.effective_priority }}</span>
        <span class="pill" :class="stateStyle(incident.state)">{{ stateLabel(incident.state) }}</span>
      </div>
      <h2>{{ incident.building }}</h2>
      <p class="muted">{{ serviceLabel(incident.service) }} · {{ incident.district }} · {{ incident.id }}</p>
    </div>
    <dl class="facts-grid">
      <div>
        <dt>Подтверждения</dt>
        <dd>{{ incident.vote_count }}</dd>
      </div>
      <div>
        <dt>Первое сообщение</dt>
        <dd>{{ cityTime(incident.first_received_at) }} (Самара)</dd>
      </div>
      <div>
        <dt>Последнее сообщение</dt>
        <dd>{{ cityTime(incident.last_received_at) }} (Самара)</dd>
      </div>
      <div>
        <dt>Ответственный</dt>
        <dd v-if="incident.assignee">
          {{ incident.assignee.name || incident.assignee.username }}<br />{{ incident.assignee.email }}
        </dd>
        <dd v-else>Не назначен</dd>
      </div>
    </dl>
    <section class="detail-section">
      <h3>Основания приоритета</h3>
      <p>
        Автоматический {{ incident.current_auto_priority }} · максимальный
        {{ incident.peak_auto_priority }}
      </p>
      <ul v-if="incident.current_auto_reasons.length">
        <li v-for="reason in incident.current_auto_reasons" :key="reason">
          {{ reasonLabel(reason) }}
        </li>
      </ul>
      <p v-if="incident.peak_auto_reasons.length" class="muted">
        Максимальный зафиксирован {{ cityTime(incident.peak_auto_at) }} ·
        {{ incident.peak_auto_reasons.map(reasonLabel).join(', ') }}
      </p>
      <p v-if="incident.manual_priority">
        Ручной {{ incident.manual_priority }} ·
        {{ incident.manual_priority_reason }}
      </p>
      <p v-if="incident.needs_review" class="notice warning">
        Нужна проверка.
        {{ incident.review_reasons.map(reasonLabel).join(', ') }}
      </p>
    </section>
    <section
      v-if="
        incident.active_buildings.length > 1 ||
        incident.historical_buildings.some(({ id }) => id !== incident.building_id)
      "
      class="detail-section"
    >
      <h3>Связанные дома</h3>
      <ul v-if="incident.active_buildings.length">
        <li v-for="building in incident.active_buildings" :key="building.id">{{ building.label }}</li>
      </ul>
      <details v-if="incident.historical_buildings.length">
        <summary>История домов ({{ incident.historical_buildings.length }})</summary>
        <ul>
          <li v-for="building in incident.historical_buildings" :key="building.id">{{ building.label }}</li>
        </ul>
      </details>
    </section>
    <section class="detail-section">
      <h3>Работы</h3>
      <p v-if="!incident.repairs?.length && !incident.linked_repair_id" class="muted">
        Подходящих работ нет.
      </p>
      <button
        v-if="incident.linked_repair_id"
        class="button secondary"
        type="button"
        @click="emit('repair', incident.linked_repair_id)"
      >
        Открыть связанную работу
      </button>
      <ul v-if="incident.repairs?.length">
        <li v-for="repair in incident.repairs" :key="repair.id">
          <button class="table-link" type="button" @click="emit('repair', repair.id)">
            {{ repair.description || repair.id }}
          </button>
          · {{ stateLabel(repair.status) }}
        </li>
      </ul>
      <ul v-if="incident.repair_coverage_issues.length">
        <li v-for="issue in incident.repair_coverage_issues" :key="issue.building_id">
          {{ incident.active_buildings.find(({ id }) => id === issue.building_id)?.label }}
          · {{ reasonLabel(issue.reason) }}
        </li>
      </ul>
      <button
        v-if="incident.last_linked_repair_id && incident.last_linked_repair_id !== incident.linked_repair_id"
        class="button secondary"
        type="button"
        @click="emit('repair', incident.last_linked_repair_id)"
      >
        Открыть предыдущую работу
      </button>
    </section>
    <button
      v-if="incident.target_id"
      class="button secondary"
      type="button"
      @click="emit('incident', incident.target_id)"
    >
      Открыть итоговый инцидент
    </button>
    <IncidentOperations
      v-if="incident.state === 'OPEN' || incident.state === 'INVESTIGATING'"
      :incident="incident"
      @refresh="emit('refresh')"
    />
    <HistoryPanel :audit="incident.audit" :memberships="incident.memberships" />
  </div>
</template>

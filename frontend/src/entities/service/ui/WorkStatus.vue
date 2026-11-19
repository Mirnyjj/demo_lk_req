<script setup lang="ts">
import { cityTime } from '@/shared/lib'
import { serviceLabel } from '../model/labels'
import type { BuildingStatus, ReportStatus } from '@/shared/api'

defineProps<{ status: BuildingStatus | ReportStatus }>()
</script>

<template>
  <div class="work-status">
    <div v-if="'message' in status" class="status-banner" role="status">
      <span class="pill">{{ serviceLabel(status.service) }}</span>
      <h2>{{ status.message }}</h2>
      <p class="muted">Данные обновлены {{ cityTime(status.status_updated_at) }} (Самара)</p>
    </div>

    <section v-if="status.current_work.work" class="work-entry" aria-label="Текущие работы">
      <span class="pill warning">Работы ведутся</span>
      <p>{{ status.current_work.work.description }}</p>
      <dl>
        <div v-if="status.current_work.work.planned_start">
          <dt>Плановое начало</dt>
          <dd>{{ cityTime(status.current_work.work.planned_start) }}</dd>
        </div>
        <div v-if="status.current_work.work.eta">
          <dt>Ожидаемое восстановление</dt>
          <dd>{{ cityTime(status.current_work.work.eta) }}</dd>
        </div>
        <div>
          <dt>Обновлено</dt>
          <dd>{{ cityTime(status.current_work.work.updated_at) }} (Самара)</dd>
        </div>
      </dl>
      <p v-if="!status.current_work.work.eta && !('message' in status)" class="muted">
        Срок восстановления уточняется.
      </p>
    </section>
    <p v-else-if="status.current_work.kind === 'MULTIPLE' && !('message' in status)" class="notice">
      Работы ведутся. Общий срок восстановления уточняется.
    </p>
    <p v-else-if="status.current_work.kind === 'NONE' && !('message' in status)" class="notice">
      Активных работ по этой услуге нет.
    </p>

    <section v-if="status.planned_work" class="work-entry" aria-label="Запланированные работы">
      <span class="pill">Запланировано</span>
      <p>{{ status.planned_work.description }}</p>
      <dl>
        <div>
          <dt>Плановое начало</dt>
          <dd>{{ cityTime(status.planned_work.planned_start) }}</dd>
        </div>
        <div v-if="status.planned_work.eta">
          <dt>Ожидаемое восстановление</dt>
          <dd>{{ cityTime(status.planned_work.eta) }}</dd>
        </div>
        <div>
          <dt>Обновлено</dt>
          <dd>{{ cityTime(status.planned_work.updated_at) }} (Самара)</dd>
        </div>
      </dl>
    </section>

    <p v-if="status.has_overdue_start" class="notice warning">
      Начало запланированных работ не подтверждено. Информация уточняется.
    </p>
    <section
      v-if="'completed_work' in status && status.completed_work"
      class="work-entry"
      aria-label="История работ"
    >
      <span class="pill">Связанные работы завершены</span>
      <p>{{ status.completed_work.description }}</p>
      <dl>
        <div>
          <dt>Фактическое завершение</dt>
          <dd>{{ cityTime(status.completed_work.actual_completed_at) }} (Самара)</dd>
        </div>
      </dl>
    </section>
    <p v-if="'processing_delayed' in status && status.processing_delayed" class="notice warning">
      Обработка задерживается. Повторно отправлять сообщение не нужно.
    </p>
  </div>
</template>

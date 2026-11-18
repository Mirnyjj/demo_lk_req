<script setup lang="ts">
import type { Audit, Membership } from '../../shared/dispatchTypes'
import { cityTime } from '../../shared/labels'
import { reasonLabel } from './queueLabels'

defineProps<{ audit?: Audit[]; memberships?: Membership[] }>()
</script>

<template>
  <section class="detail-section">
    <h3>Хронология</h3>
    <p v-if="!audit?.length && !memberships?.length" class="muted">Событий пока нет.</p>
    <ol v-if="audit?.length" class="history-list">
      <li v-for="(entry, index) in audit" :key="entry.id || index">
        <strong>{{ reasonLabel(entry.action) }}</strong>
        <span v-if="entry.actor"> · {{ entry.actor.name || entry.actor.username }}</span>
        <p v-if="entry.reason">{{ entry.reason }}</p>
        <small>{{ cityTime(entry.occurred_at || entry.created_at) }} (Самара)</small>
      </li>
    </ol>
    <details v-if="memberships?.length">
      <summary>История связей с инцидентами</summary>
      <ul class="history-list">
        <li v-for="(entry, index) in memberships" :key="index">
          <strong>{{ entry.address || entry.incident_id || entry.report_id }}</strong
          ><br />
          <small
            >{{ cityTime(entry.linked_at) }} (Самара) ·
            {{ entry.ended_at ? 'Связь завершена' : 'Текущая связь' }}</small
          >
          <small v-if="entry.ended_at"> — {{ cityTime(entry.ended_at) }}</small>
        </li>
      </ul>
    </details>
  </section>
</template>

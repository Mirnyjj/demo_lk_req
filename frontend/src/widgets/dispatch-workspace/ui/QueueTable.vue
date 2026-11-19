<script setup lang="ts">
import type { View } from '@/shared/api'
import { cityTime } from '@/shared/lib'
import { serviceLabel } from '@/entities/service'
import { stateLabel, stateStyle } from '@/entities/dispatch-record'
import type { Row } from '../model/useQueue'

defineProps<{ view: View; rows: Row[]; selected?: string; checked: string[] }>()
const emit = defineEmits<{
  select: [row: Row]
  toggle: [id: string, checked: boolean]
}>()
</script>

<template>
  <div class="table-scroll" tabindex="0" role="region" aria-label="Таблица очереди">
    <table class="queue-table">
      <thead>
        <tr>
          <th v-if="view === 'reports'" scope="col">
            <span class="sr-only">Отметить</span>
          </th>
          <th scope="col">
            {{ view === 'incidents' ? 'Зона' : view === 'reports' ? 'Адрес' : 'Работа' }}
          </th>
          <th scope="col">Услуга</th>
          <th scope="col">Статус</th>
          <th v-if="view === 'incidents'" scope="col">Приоритет</th>
          <th v-if="view === 'incidents'" scope="col">Голоса / дома</th>
          <th scope="col">Время (Самара)</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="row in rows" :key="row.id" :class="{ 'selected-row': selected === row.id }">
          <td v-if="'address' in row" class="row-check" data-label="Отметить">
            <input
              type="checkbox"
              :aria-label="'Выбрать сигнал по адресу ' + row.address"
              :disabled="!!row.cluster_excluded_reason"
              :checked="checked.includes(row.id)"
              @change="emit('toggle', row.id, ($event.target as HTMLInputElement).checked)"
            />
          </td>
          <th scope="row">
            <button class="table-link" type="button" @click="emit('select', row)">
              {{
                'active_buildings' in row
                  ? row.zone
                  : 'address' in row
                    ? row.address
                    : row.description || 'Ремонт без описания'
              }}
            </button>
          </th>
          <td data-label="Услуга">{{ serviceLabel(row.service) }}</td>
          <td data-label="Статус">
            <span class="pill" :class="stateStyle('status' in row ? row.status : row.state)">
              {{ stateLabel('status' in row ? row.status : row.state) }}
            </span>
          </td>
          <template v-if="'effective_priority' in row">
            <td data-label="Приоритет">
              <span class="pill" :class="row.effective_priority === 'P3' ? '' : 'warning'">{{
                row.effective_priority
              }}</span>
            </td>
            <td data-label="Голоса / дома">{{ row.vote_count }} / {{ row.vote_building_ids.length }}</td>
          </template>
          <td data-label="Время (Самара)">
            {{
              cityTime(
                'first_received_at' in row
                  ? row.first_received_at
                  : 'received_at' in row
                    ? row.received_at
                    : row.updated_at,
              )
            }}
          </td>
        </tr>
      </tbody>
    </table>
  </div>
</template>

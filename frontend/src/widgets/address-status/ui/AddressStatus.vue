<script setup lang="ts">
import { toRef } from 'vue'
import type { Address, Service } from '@/shared/api'
import { serviceLabel, WorkStatus } from '@/entities/service'
import { AddressMap } from '@/entities/address'

import { useBuildingStatus } from '../model/useBuildingStatus'

const props = defineProps<{ address: Address | null; service: Service | null }>()
const { status, loading, error, refresh } = useBuildingStatus(
  toRef(props, 'address'),
  toRef(props, 'service'),
)
</script>

<template>
  <aside class="panel area-status" aria-labelledby="area-status-title">
    <div class="section-title">
      <span class="status-symbol" aria-hidden="true">⌖</span>
      <h2 id="area-status-title">Работы по адресу</h2>
    </div>
    <div v-if="!address" class="address-empty">
      <svg viewBox="0 0 120 100" fill="none" aria-hidden="true">
        <path
          d="M16 83V35h30v48m0-19h22V17h32v66M8 83h104M25 46h10m-10 14h10m42-29h13m-13 15h13m-13 15h13"
          stroke="currentColor"
          stroke-width="3"
          stroke-linecap="round"
        />
        <circle cx="51" cy="41" r="16" fill="white" stroke="#ed6a18" stroke-width="3" />
        <path d="m62 54 10 12" stroke="#ed6a18" stroke-width="4" stroke-linecap="round" />
      </svg>
      <h3>Что происходит у вас дома?</h3>
      <p class="muted">Выберите адрес в форме. Здесь появятся текущие работы и сроки восстановления.</p>
    </div>
    <template v-else>
      <p class="address-label">{{ address.label }}</p>
      <p v-if="!address.services.length" class="notice warning" role="status">
        Отправка сообщений доступна после регистрации дома и его услуг диспетчером.
      </p>
      <p v-else-if="loading" role="status" class="muted">Проверяем реестр работ…</p>
      <div v-else-if="error" role="alert">
        <p class="notice error">{{ error }}</p>
        <button type="button" class="button secondary" @click="refresh">Проверить снова</button>
      </div>
      <template v-else-if="status">
        <p class="muted">{{ serviceLabel(status.service) }}</p>
        <WorkStatus :status="status" />
      </template>
      <AddressMap :address="address" />
    </template>
  </aside>
</template>

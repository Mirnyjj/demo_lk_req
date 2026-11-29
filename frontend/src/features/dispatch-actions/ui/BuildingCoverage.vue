<script setup lang="ts">
import { ref } from 'vue'
import { AddressSearch } from '@/entities/address'
import { serviceLabel } from '@/entities/service'
import type { Address } from '@/shared/api'

const address = ref<Address | null>(null)
</script>

<template>
  <details class="panel stack">
    <summary>Справочник адресов и услуг</summary>
    <AddressSearch v-model="address" label="Найти дом в справочнике" catalog-only />
    <section v-if="address" aria-label="Подключённые услуги дома">
      <strong>{{ address.label }}</strong>
      <ul v-if="address.services.length">
        <li v-for="service in address.services" :key="service">{{ serviceLabel(service) }}</li>
      </ul>
      <p v-else>Услуги этому дому пока не назначены.</p>
    </section>
  </details>
</template>

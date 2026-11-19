<script setup lang="ts">
import { useId, watch } from 'vue'
import AddressSearch from '../address/AddressSearch.vue'
import { services } from '../../shared/labels'
import type { Address, Service } from '../../shared/publicApi'

export type AccountDraft = { full_name: string; email: string; address: Address | null; services: Service[] }
defineProps<{ disabled?: boolean }>()
const draft = defineModel<AccountDraft>({ required: true })
const id = useId()
watch(
  () => draft.value.address?.id,
  () => {
    draft.value.services = draft.value.services.filter((service) =>
      draft.value.address?.services.includes(service),
    )
  },
  { flush: 'sync' },
)
</script>

<template>
  <label class="field" :for="id + '-name'"
    >ФИО
    <input
      :id="id + '-name'"
      v-model="draft.full_name"
      autocomplete="name"
      maxlength="150"
      required
      :disabled="disabled"
    />
  </label>
  <label class="field" :for="id + '-email'"
    >Email
    <input
      :id="id + '-email'"
      v-model="draft.email"
      type="email"
      autocomplete="email"
      maxlength="254"
      required
      :disabled="disabled"
    />
  </label>
  <AddressSearch v-model="draft.address" :disabled="disabled" />
  <fieldset class="service-choices" :disabled="disabled">
    <legend>Подключённые услуги</legend>
    <p class="field-hint">Выберите услуги для личного кабинета. Доступность по адресу задаёт диспетчер.</p>
    <label v-for="(label, service) in services" :key="service" class="service-choice">
      <input
        v-model="draft.services"
        type="checkbox"
        :value="service"
        :disabled="disabled || !draft.address?.services.includes(service)"
      />
      <span
        >{{ label
        }}<small v-if="draft.address && !draft.address.services.includes(service)"
          >Не назначена этому дому</small
        ></span
      >
    </label>
  </fieldset>
  <p v-if="draft.address && !draft.address.services.length" class="notice warning" role="status">
    Адрес сохранится в кабинете. Для обращений диспетчер должен назначить обслуживание дома.
  </p>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { type Catalog, type Address, csrfToken, errorMessage, request } from '@/shared/api'

import BuildingFields, { type BuildingDraft } from './BuildingFields.vue'

const props = defineProps<{ catalog: Catalog | null }>()
const emit = defineEmits<{ saved: [] }>()
const draft = ref<BuildingDraft>({
  district_id: null,
  street: '',
  number: '',
  block: '',
  longitude: null,
  latitude: null,
  services: [],
})
const busy = ref(false)
const error = ref('')
const saved = ref('')
async function submit() {
  const district = props.catalog?.districts.find((item) => String(item.id) === draft.value.district_id)
  if (!district || busy.value) return
  busy.value = true
  error.value = saved.value = ''
  try {
    const result = await request<Address>('/dispatch/buildings', {
      method: 'POST',
      csrf: await csrfToken(),
      body: {
        ...draft.value,
        city: district.city,
        district_id: district.id,
      },
    })
    saved.value = result.label
    emit('saved')
  } catch (cause) {
    error.value = errorMessage(cause)
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <details class="panel building-manager">
    <summary>Добавить адрес</summary>
    <p class="muted">
      Найдите дом или заполните адрес вручную. Зона обслуживания определится по координатам в выбранном
      районе.
    </p>
    <form v-if="catalog" class="stack" aria-label="Добавление адреса" @submit.prevent="submit">
      <BuildingFields v-model="draft" :catalog="catalog" :disabled="busy" />
      <p v-if="error" class="notice error" role="alert">{{ error }}</p>
      <p v-if="saved" class="notice" role="status">Адрес сохранён: {{ saved }}</p>
      <button
        class="button primary"
        type="submit"
        :disabled="busy || !draft.district_id || !draft.services.length"
      >
        Сохранить адрес
      </button>
    </form>
    <p v-else role="status">Справочник районов загружается. Если загрузка не удалась, обновите очередь.</p>
  </details>
</template>

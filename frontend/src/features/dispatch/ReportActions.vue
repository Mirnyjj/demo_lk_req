<script setup lang="ts">
import { ref } from 'vue'
import AppSelect from '../../components/AppSelect.vue'
import { serviceOptions } from '../../lib/selectOptions'
import { operate } from '../../shared/dispatchApi'
import type { Report } from '../../shared/dispatchTypes'
import type { Service } from '../../shared/publicApi'
import { useAction } from './useAction'

const props = defineProps<{ report: Report }>()
const emit = defineEmits<{ refresh: [] }>()
const showForm = ref(false)
const reason = ref('')
const service = ref<Service | null>(props.report.service)
const { run, error, busy } = useAction(() => emit('refresh'))

async function classify() {
  if (!service.value || !reason.value.trim()) return
  const success = await run(() =>
    operate('reports', props.report.id, 'classify', {
      service: service.value,
      reason: reason.value.trim(),
      version: props.report.version,
    }),
  )
  if (success) showForm.value = false
}

function reprocess() {
  void run(() => operate('reports', props.report.id, 'reprocess', { version: props.report.version }))
}
</script>

<template>
  <section class="detail-section">
    <h3>Действия</h3>
    <div class="actions">
      <button class="button secondary" type="button" @click="showForm = !showForm">Классифицировать</button>
      <button
        v-if="report.state === 'PROCESSING_FAILED'"
        :disabled="busy"
        class="button secondary"
        type="button"
        @click="reprocess"
      >
        Повторить обработку
      </button>
    </div>
    <form v-if="showForm" class="stack action-form" @submit.prevent="classify">
      <label class="field">
        Услуга
        <AppSelect
          v-model="service"
          :options="serviceOptions"
          placeholder="Выберите услугу"
          aria-label="Услуга"
          required
        />
      </label>
      <label class="field">Причина <textarea v-model="reason" rows="2" required /></label>
      <button class="button primary" type="submit" :disabled="busy || !service || !reason.trim()">
        Сохранить решение
      </button>
    </form>
    <p v-if="error" class="notice error" role="alert">{{ error }}</p>
  </section>
</template>

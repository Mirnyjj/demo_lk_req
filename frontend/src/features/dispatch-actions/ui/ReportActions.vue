<script setup lang="ts">
import { computed, ref } from 'vue'
import { AppSelect } from '@/shared/ui'
import { serviceOptions } from '@/entities/service'
import { operate, type Report, type Service } from '@/shared/api'

import { useAction } from '../model/useAction'

const props = defineProps<{ report: Report }>()
const emit = defineEmits<{ refresh: [] }>()
const showForm = ref(false)
const reason = ref('')
const service = ref<Service | null>(props.report.service)
const { run, error, busy } = useAction(() => emit('refresh'))
const version = ref(props.report.version)
const stale = computed(() => version.value !== props.report.version)
const canSubmit = computed(() => !busy.value && !stale.value && !!service.value && !!reason.value.trim())

function start() {
  version.value = props.report.version
  service.value = props.report.service
  reason.value = ''
  error.value = ''
  showForm.value = true
}

async function classify() {
  if (!canSubmit.value) return
  const success = await run(() =>
    operate('reports', props.report.id, 'classify', {
      service: service.value,
      reason: reason.value.trim(),
      version: version.value,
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
      <button class="button secondary" type="button" :disabled="busy || showForm" @click="start">
        Классифицировать
      </button>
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
      <p v-if="stale" class="notice warning" role="alert">
        Запись изменилась. Отмените действие и откройте форму заново.
      </p>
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
      <div class="actions">
        <button class="button primary" type="submit" :disabled="!canSubmit">Сохранить решение</button>
        <button class="button quiet" type="button" :disabled="busy" @click="showForm = false">Отмена</button>
      </div>
    </form>
    <p v-if="error" class="notice error" role="alert">{{ error }}</p>
  </section>
</template>

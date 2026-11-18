<script setup lang="ts">
import { ref } from 'vue'
import { createIncident } from '../../shared/dispatchApi'
import { useAction } from './useAction'

const props = defineProps<{ reports: string[] }>()
const emit = defineEmits<{ created: []; clear: []; refresh: [] }>()
const opened = ref(false)
const reason = ref('')
const { run, busy, error } = useAction(() => emit('refresh'))

async function create() {
  if (!reason.value.trim() || !props.reports.length) return
  if (await run(() => createIncident(props.reports, reason.value.trim()))) {
    opened.value = false
    reason.value = ''
    emit('created')
  }
}
</script>

<template>
  <section v-if="reports.length" class="selection-bar" aria-label="Выбранные сигналы">
    <div class="actions">
      <strong>Выбрано: {{ reports.length }}</strong>
      <button class="button secondary" type="button" :disabled="busy" @click="opened = !opened">
        Создать инцидент
      </button>
      <button class="button quiet" type="button" :disabled="busy" @click="emit('clear')">Снять выбор</button>
    </div>
    <form v-if="opened" class="stack action-form" @submit.prevent="create">
      <label class="field">Причина <textarea v-model="reason" required rows="2" /></label>
      <button class="button primary" type="submit" :disabled="busy || !reason.trim()">Создать</button>
      <p v-if="error" class="notice error" role="alert">{{ error }}</p>
    </form>
  </section>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { operate } from '../../shared/dispatchApi'
import type { Incident, Priority } from '../../shared/dispatchTypes'
import { ApiError } from '../../shared/http'
import { useAction } from './useAction'
import { useMergeCandidates } from './useMergeCandidates'

type Action = 'resolve' | 'priority' | 'link-repair' | 'merge'
const props = defineProps<{ incident: Incident }>()
const emit = defineEmits<{ refresh: [] }>()
const action = ref<Action | null>(null)
const reason = ref('')
const priority = ref<Priority | null>(null)
const repair = ref('')
const target = ref('')
const { candidates, mergeError, loadingCandidates, loadCandidates, cancelCandidates } = useMergeCandidates()
const { run, busy, error } = useAction(() => emit('refresh'))

function choose(selected: Action) {
  action.value = selected
  error.value = ''
  reason.value = ''
  priority.value = props.incident.manual_priority
  repair.value = ''
  target.value = ''
  if (selected === 'merge') void loadCandidates(props.incident)
  else cancelCandidates()
}

function claim() {
  void run(() =>
    operate('incidents', props.incident.id, 'claim', {
      version: props.incident.version,
    }),
  )
}

async function submit() {
  if (!action.value || !reason.value.trim()) return
  const payload: Record<string, string | number | null> = {
    version: props.incident.version,
    reason: reason.value.trim(),
  }
  if (action.value === 'priority') payload.priority = priority.value
  if (action.value === 'link-repair') {
    if (!repair.value) return
    payload.repair_id = repair.value
  }
  if (action.value === 'merge') {
    const selected = candidates.value.find((item) => item.id === target.value)
    if (!selected) return
    payload.target_id = selected.id
    payload.target_version = selected.version
  }
  const selectedAction = action.value
  const success = await run(async () => {
    try {
      return await operate('incidents', props.incident.id, selectedAction, payload)
    } catch (cause) {
      if (cause instanceof ApiError && cause.status === 409 && selectedAction === 'merge') {
        target.value = ''
        void loadCandidates(props.incident)
      }
      throw cause
    }
  })
  if (success) action.value = null
}
</script>

<template>
  <section class="detail-section">
    <h3>Действия</h3>
    <div class="actions">
      <button
        v-if="incident.state === 'OPEN' && !incident.assignee"
        class="button primary"
        type="button"
        :disabled="busy"
        @click="claim"
      >
        Взять в работу
      </button>
      <button class="button secondary" type="button" :disabled="busy" @click="choose('resolve')">
        Закрыть инцидент
      </button>
      <button class="button secondary" type="button" :disabled="busy" @click="choose('priority')">
        Изменить приоритет
      </button>
      <button class="button secondary" type="button" :disabled="busy" @click="choose('link-repair')">
        Привязать ремонт
      </button>
      <button class="button secondary" type="button" :disabled="busy" @click="choose('merge')">
        Объединить
      </button>
    </div>
    <form v-if="action" class="stack action-form" @submit.prevent="submit">
      <label v-if="action === 'priority'" class="field">
        Ручной приоритет
        <select v-model="priority">
          <option :value="null">Автоматический</option>
          <option v-for="item in ['P1', 'P2', 'P3']" :key="item">
            {{ item }}
          </option>
        </select>
      </label>
      <label v-if="action === 'link-repair'" class="field">
        Подходящий ремонт
        <select v-model="repair" required>
          <option value="" disabled>Выберите запись</option>
          <option
            v-for="item in incident.repairs?.filter(({ status }) => status === 'ACTIVE')"
            :key="item.id"
            :value="item.id"
          >
            {{ item.description || item.id }}
          </option>
        </select>
      </label>
      <label v-if="action === 'merge'" class="field">
        Итоговый инцидент
        <select v-model="target" required>
          <option value="" disabled>Выберите инцидент</option>
          <option v-for="item in candidates" :key="item.id" :value="item.id">
            {{ item.zone }} · {{ item.effective_priority }} ·
            {{ item.id.slice(0, 8) }}
          </option>
        </select>
        <small v-if="mergeError" role="alert">{{ mergeError }}</small>
        <small v-else-if="loadingCandidates" role="status">Загружаем инциденты…</small>
        <small v-else-if="!candidates.length">Нет инцидентов для объединения.</small>
      </label>
      <label class="field">Причина <textarea v-model="reason" required rows="2" /></label>
      <div class="actions">
        <button class="button primary" type="submit" :disabled="busy || !reason.trim()">Подтвердить</button>
        <button class="button quiet" type="button" :disabled="busy" @click="action = null">Отмена</button>
      </div>
    </form>
    <p v-if="error" class="notice error" role="alert">{{ error }}</p>
  </section>
</template>

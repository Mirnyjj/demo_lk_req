<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { WorkStatus, isNewerStatus } from '@/entities/service'
import { useResidentAccount } from '@/entities/session'

import { ApiError, errorMessage, getReportStatus, type ReportStatus } from '@/shared/api'

const route = useRoute()
const account = useResidentAccount()
const token = computed(() => String(route.params.token))
const status = ref<ReportStatus | null>(null)
const loading = ref(false)
const unavailable = ref(false)
const error = ref('')
const copied = ref(false)
let request: AbortController | undefined

async function refresh() {
  if (loading.value || unavailable.value) return
  const controller = new AbortController()
  request = controller
  loading.value = true
  error.value = ''
  try {
    const result = await getReportStatus(token.value, controller.signal)
    if (isNewerStatus(result.evaluated_at, status.value?.evaluated_at)) status.value = result
  } catch (cause) {
    if (controller.signal.aborted) return
    if (cause instanceof ApiError && cause.status === 404) {
      status.value = null
      unavailable.value = true
    } else {
      error.value = errorMessage(cause)
    }
  } finally {
    if (!controller.signal.aborted) loading.value = false
  }
}

async function copyLink() {
  try {
    await navigator.clipboard.writeText(window.location.href)
    copied.value = true
  } catch {
    copied.value = false
  }
}

watch(
  token,
  () => {
    request?.abort()
    status.value = null
    unavailable.value = false
    loading.value = false
    copied.value = false
    void refresh()
  },
  { immediate: true },
)

function refreshVisible() {
  if (document.visibilityState === 'visible') void refresh()
}

const timer = setInterval(refreshVisible, 15_000)
document.addEventListener('visibilitychange', refreshVisible)
onBeforeUnmount(() => {
  clearInterval(timer)
  request?.abort()
  document.removeEventListener('visibilitychange', refreshVisible)
})
</script>

<template>
  <section class="page-container narrow status-page">
    <RouterLink to="/" class="back-link">← На главную</RouterLink>
    <h1>Статус сообщения</h1>
    <div class="panel">
      <p v-if="unavailable" class="notice" role="status">Ссылка недействительна или истекла.</p>
      <p v-else-if="loading && !status" role="status">Проверяем статус…</p>
      <WorkStatus v-if="status" :status="status" />
      <p v-if="error" class="notice error" role="alert">{{ error }}</p>
      <RouterLink
        v-if="unavailable && !account.profile"
        :to="{ path: '/login', query: { next: route.path } }"
        class="button secondary"
      >
        Войти и проверить ссылку
      </RouterLink>
      <div v-if="!unavailable" class="actions status-actions">
        <button type="button" class="button primary" :disabled="loading" @click="refresh">
          Проверить снова
        </button>
        <button v-if="status" type="button" class="button secondary" @click="copyLink">
          Скопировать ссылку
        </button>
        <span v-if="copied" role="status">Ссылка скопирована</span>
      </div>
      <p v-if="status" class="muted field-hint">Сохраните ссылку, чтобы вернуться к статусу сообщения.</p>
    </div>
  </section>
</template>

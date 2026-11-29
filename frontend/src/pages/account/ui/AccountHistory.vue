<script setup lang="ts">
import { ref, watch } from 'vue'
import { getResidentReports, type ResidentReport, type Page } from '@/shared/api'
import { useResidentAccount } from '@/entities/session'

import { cityTime } from '@/shared/lib'
import { serviceLabel } from '@/entities/service'
import { stateLabel, stateStyle } from '@/entities/dispatch-record'

const page = ref(1)
const account = useResidentAccount()
const revision = ref(0)
const listing = ref<Page<ResidentReport>>()
const loading = ref(false)
const error = ref('')
watch(
  [page, revision],
  async (_, _previous, onCleanup) => {
    const controller = new AbortController()
    onCleanup(() => controller.abort())
    loading.value = true
    error.value = ''
    try {
      listing.value = await getResidentReports(page.value, controller.signal)
    } catch (cause) {
      if (!controller.signal.aborted) error.value = account.handleError(cause)
    } finally {
      if (!controller.signal.aborted) loading.value = false
    }
  },
  { immediate: true },
)
</script>

<template>
  <section class="panel account-history" aria-labelledby="history-title" :aria-busy="loading">
    <header class="account-section-head">
      <h2 id="history-title">Мои обращения</h2>
      <button type="button" class="button quiet" :disabled="loading" @click="revision++">
        Обновить историю
      </button>
    </header>
    <p v-if="error" class="notice error" role="alert">{{ error }}</p>
    <p v-else-if="loading && !listing" role="status" class="muted">Загружаем обращения…</p>
    <p v-else-if="listing && !listing.count" class="muted">Здесь появятся ваши обращения и их статусы.</p>
    <ol v-if="listing?.results.length" class="account-report-list">
      <li v-for="report in listing.results" :key="report.id">
        <div class="actions">
          <strong>{{ serviceLabel(report.service) }}</strong
          ><span class="pill" :class="stateStyle(report.state)">{{ stateLabel(report.state) }}</span>
        </div>
        <p>{{ report.description }}</p>
        <small class="muted">{{ report.address }} · {{ cityTime(report.received_at) }}</small>
        <RouterLink v-if="report.status_url" :to="report.status_url">Открыть обращение</RouterLink>
        <small v-else class="muted">Подробный статус больше недоступен.</small>
      </li>
    </ol>
    <div v-if="listing && (listing.previous || listing.next)" class="actions pagination">
      <button class="button secondary" type="button" :disabled="!listing.previous || loading" @click="page--">
        Назад
      </button>
      <span>Страница {{ page }}</span>
      <button class="button secondary" type="button" :disabled="!listing.next || loading" @click="page++">
        Далее
      </button>
    </div>
  </section>
</template>

<script setup lang="ts">
import AddressSearch from '../features/address/AddressSearch.vue'
import WorkStatus from '../features/resident/WorkStatus.vue'
import { useBuildingStatus } from '../features/resident/useBuildingStatus'
import { useResidentForm } from '../features/resident/useResidentForm'
import { serviceLabel } from '../shared/labels'

const {
  address,
  service,
  description,
  charCount,
  valid,
  locked,
  busy,
  uncertain,
  confirmation,
  error,
  expired,
  submit,
  useSuggested,
  startNew,
} = useResidentForm()
const { status, loading, error: statusError, refresh } = useBuildingStatus(address, service)
</script>

<template>
  <div class="resident-page">
    <section class="portal-hero">
      <div class="page-container hero-content">
        <h1>Отопление и<br />горячая вода</h1>
        <p>Узнайте о работах по вашему адресу или сообщите о проблеме диспетчеру.</p>
      </div>
    </section>
    <div class="page-container portal-grid">
      <section class="panel report-form" aria-labelledby="resident-form-title">
        <h2 id="resident-form-title">Сообщить о проблеме</h2>
        <form class="stack" @submit.prevent="submit()">
          <AddressSearch v-model="address" :disabled="locked" />
          <div class="field">
            <label for="resident-service">Услуга <span class="muted">(по желанию)</span></label>
            <select id="resident-service" v-model="service" :disabled="locked">
              <option :value="null">Определить по описанию</option>
              <option v-for="item in address?.services" :key="item" :value="item">
                {{ serviceLabel(item) }}
              </option>
            </select>
          </div>
          <div class="field">
            <label for="description">Что случилось?</label>
            <textarea
              id="description"
              v-model="description"
              :disabled="locked"
              rows="4"
              :aria-invalid="charCount > 500"
              placeholder="Например, с утра холодные батареи"
              aria-describedby="description-hint description-count"
            />
            <div class="field-footer">
              <small id="description-hint">Номер квартиры, телефон и ФИО не нужны.</small>
              <small id="description-count" :class="{ 'text-danger': charCount > 500 }"
                >{{ charCount }} / 500</small
              >
            </div>
          </div>
          <div v-if="confirmation" class="notice warning" role="group" aria-label="Подтверждение услуги">
            <p>
              В описании указана другая услуга —
              {{ serviceLabel(confirmation.service) }}.
            </p>
            <div class="actions">
              <button
                v-if="address?.services.includes(confirmation.service)"
                class="button secondary"
                type="button"
                @click="useSuggested(confirmation.service)"
              >
                Выбрать предложенную
              </button>
              <button class="button primary" type="button" @click="submit(confirmation.token)">
                Подтвердить {{ serviceLabel(service).toLowerCase() }}
              </button>
            </div>
          </div>
          <p v-if="error" class="notice error" role="alert">{{ error }}</p>
          <div class="actions">
            <button
              v-if="!confirmation && !expired"
              :disabled="busy || (!valid && !uncertain)"
              type="submit"
              class="button primary"
            >
              {{ busy ? 'Отправляем…' : uncertain ? 'Повторить отправку' : 'Отправить сообщение' }}
            </button>
            <button v-if="expired" class="button secondary" type="button" @click="startNew">
              Начать новое сообщение
            </button>
          </div>
        </form>
      </section>
      <aside class="panel area-status" aria-labelledby="area-status-title">
        <h2 id="area-status-title">Работы по адресу</h2>
        <p v-if="!address" class="muted">
          Выберите дом из подсказок, чтобы проверить текущие и запланированные работы.
        </p>
        <template v-else>
          <p class="address-label">{{ address.label }}</p>
          <p v-if="loading" role="status" class="muted">Проверяем реестр работ…</p>
          <div v-else-if="statusError" role="alert">
            <p class="notice error">{{ statusError }}</p>
            <button type="button" class="button secondary" @click="refresh">Проверить снова</button>
          </div>
          <template v-else-if="status">
            <p class="muted">{{ serviceLabel(status.service) }}</p>
            <WorkStatus :status="status" />
          </template>
        </template>
      </aside>
    </div>
  </div>
</template>

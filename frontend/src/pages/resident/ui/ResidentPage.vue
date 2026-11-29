<script setup lang="ts">
import { storeToRefs } from 'pinia'
import { watch } from 'vue'
import { useRouter } from 'vue-router'
import { AppSelect } from '@/shared/ui'
import { useResidentAccount } from '@/entities/session'
import { AddressStatus } from '@/widgets/address-status'
import { useResidentForm } from '@/features/report-submission'
import { serviceLabel } from '@/entities/service'

const account = useResidentAccount()
const { profile, authRequired } = storeToRefs(account)
const router = useRouter()
watch(authRequired, (required) => {
  if (required) void router.replace({ path: '/login', query: { next: '/' } })
})
const {
  address,
  service,
  description,
  charCount,
  serviceOptions,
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
} = useResidentForm(profile, account.handleError)
</script>

<template>
  <div v-if="profile" class="resident-page">
    <div class="page-container portal-grid">
      <section class="panel report-form" aria-labelledby="resident-form-title">
        <h2 id="resident-form-title" tabindex="-1">Сообщить о проблеме</h2>
        <p class="form-intro muted">Опишите, что случилось. Мы передадим сообщение диспетчеру.</p>
        <form class="stack" @submit.prevent="submit()">
          <div class="resident-address">
            <strong>{{ address?.label }}</strong
            ><RouterLink to="/account">Изменить адрес и услуги</RouterLink>
          </div>
          <p v-if="address && !address.services.length" class="notice warning" role="status">
            По этому адресу пока нет обслуживаемых услуг для новых обращений.
          </p>
          <p v-else-if="!serviceOptions.length" class="notice warning" role="status">
            В кабинете не выбраны обслуживаемые услуги. Проверьте настройки профиля.
          </p>
          <div class="field">
            <label for="resident-service">Услуга</label>
            <AppSelect
              id="resident-service"
              v-model="service"
              :disabled="locked"
              :options="serviceOptions.map((value) => ({ value, label: serviceLabel(value) }))"
              placeholder="Выберите подключённую услугу"
              required
            />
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
                v-if="serviceOptions.includes(confirmation.service)"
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
          <p class="field-hint">
            <a href="/privacy" target="_blank" rel="noopener">Политика обработки персональных данных</a>
          </p>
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
      <AddressStatus v-if="service" :address="address" :service="service" />
    </div>
  </div>
</template>

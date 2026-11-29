<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { AppSelect } from '@/shared/ui'
import type { Service } from '@/shared/api'
import { useRouter } from 'vue-router'
import AccountHistory from './AccountHistory.vue'
import { ProfileEditor } from '@/features/resident-account'
import { useResidentAccount } from '@/entities/session'
import { AddressStatus } from '@/widgets/address-status'
import { serviceLabel } from '@/entities/service'

const account = useResidentAccount()
const router = useRouter()
const editing = ref(false)
const activeService = ref<Service | null>(account.profile?.services[0] || null)
const options = computed(
  () => account.profile?.services.map((value) => ({ value, label: serviceLabel(value) })) || [],
)
watch(
  () => account.profile,
  () => {
    if (!account.profile?.services.includes(activeService.value!))
      activeService.value = account.profile?.services[0] || null
  },
)
watch(
  () => account.authRequired,
  (required) => {
    if (required) void router.replace('/login')
  },
)
async function signOut() {
  if (await account.signOut()) await router.replace('/login')
}
</script>

<template>
  <section v-if="account.profile" class="page-container account-page">
    <header class="account-heading">
      <div>
        <h1>Личный кабинет</h1>
        <p class="muted">{{ account.profile.full_name }}</p>
      </div>
      <div class="actions">
        <RouterLink to="/" class="button primary">Новое обращение</RouterLink
        ><button type="button" class="button secondary" :disabled="account.busy" @click="signOut">
          Выйти из кабинета
        </button>
      </div>
    </header>
    <p v-if="account.error" class="notice error" role="alert">{{ account.error }}</p>
    <div class="account-grid">
      <div class="stack">
        <section class="panel account-card">
          <div class="account-section-head">
            <h2>Мой дом</h2>
            <button class="button quiet" type="button" @click="editing = !editing">Адрес и услуги</button>
          </div>
          <p class="account-number">
            Лицевой счёт <strong data-account-number>{{ account.profile.account_number }}</strong>
          </p>
          <p>{{ account.profile.address?.label || 'Адрес не выбран' }}</p>
          <ul class="account-services">
            <li v-for="service in account.profile.services" :key="service">{{ serviceLabel(service) }}</li>
          </ul>
          <p
            v-if="account.profile.address && !account.profile.address.services.length"
            class="notice warning"
            role="status"
          >
            По этому адресу пока нет обслуживаемых услуг для новых обращений.
          </p>
          <p v-else-if="!account.profile.services.length" class="notice warning" role="status">
            Выберите подключённые услуги в настройках профиля.
          </p>
        </section>
        <ProfileEditor v-if="editing" @close="editing = false" />
        <AccountHistory />
      </div>
      <div v-if="options.length" class="stack">
        <div class="field">
          <label for="account-work-service">Услуга для проверки работ</label
          ><AppSelect id="account-work-service" v-model="activeService" :options="options" />
        </div>
        <AddressStatus :address="account.profile.address" :service="activeService" />
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import AccountDetails, { type AccountDraft } from './AccountDetails.vue'
import { useResidentAccount } from '@/entities/session'
import { saveProfile } from '@/shared/api'

const emit = defineEmits<{ close: [] }>()
const account = useResidentAccount()
const draft = ref<AccountDraft>({
  full_name: account.profile?.full_name || '',
  email: account.profile?.email || '',
  address: account.profile?.address || null,
  services: [...(account.profile?.services || [])],
})
const error = ref('')
const busy = ref(false)
async function submit() {
  const profile = account.profile
  if (!profile || !draft.value.address || busy.value) return
  busy.value = true
  error.value = ''
  try {
    const updated = await saveProfile({
      full_name: draft.value.full_name.trim(),
      email: draft.value.email.trim(),
      building_id: draft.value.address.id,
      services: draft.value.services,
    })
    if (account.profile !== profile) return
    account.setProfile(updated)
    emit('close')
  } catch (cause) {
    if (account.profile === profile) error.value = account.handleError(cause)
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <section class="panel">
    <h2>Адрес и услуги</h2>
    <form class="stack" @submit.prevent="submit">
      <AccountDetails v-model="draft" :disabled="busy" />
      <p class="field-hint">
        <a href="/privacy" target="_blank" rel="noopener">Политика обработки персональных данных</a>
      </p>
      <p v-if="error" class="notice error" role="alert">{{ error }}</p>
      <div class="actions">
        <button type="submit" class="button primary" :disabled="busy || !draft.address">
          Сохранить профиль
        </button>
        <button type="button" class="button quiet" :disabled="busy" @click="emit('close')">Отмена</button>
      </div>
    </form>
  </section>
</template>

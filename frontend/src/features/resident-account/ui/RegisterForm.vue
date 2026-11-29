<script setup lang="ts">
import { ref } from 'vue'
import AccountDetails, { type AccountDraft } from './AccountDetails.vue'
import { useResidentAccount } from '@/entities/session'
import { registrationConsentVersion } from '@/shared/api'

const emit = defineEmits<{ completed: [] }>()
const account = useResidentAccount()
const username = ref('')
const password = ref('')
const agreed = ref(false)
const emptyDraft = (): AccountDraft => ({ full_name: '', email: '', address: null, services: [] })
const draft = ref(emptyDraft())
async function submit() {
  if (!draft.value.address || !agreed.value) return
  if (
    await account.register({
      username: username.value.trim(),
      password: password.value,
      full_name: draft.value.full_name.trim(),
      email: draft.value.email.trim(),
      building_id: draft.value.address.id,
      services: draft.value.services,
      consent_version: registrationConsentVersion,
    })
  ) {
    draft.value = emptyDraft()
    username.value = ''
    password.value = ''
    agreed.value = false
    emit('completed')
  }
}
</script>

<template>
  <form class="stack" @submit.prevent="submit">
    <p class="notice" role="note">Демонстрационный стенд. Вводите только вымышленные данные.</p>
    <AccountDetails v-model="draft" :disabled="account.busy" catalog-only />
    <label class="field" for="register-login"
      >Логин
      <input
        id="register-login"
        v-model="username"
        autocomplete="username"
        maxlength="150"
        required
        :disabled="account.busy"
      />
    </label>
    <label class="field" for="register-password"
      >Пароль
      <input
        id="register-password"
        v-model="password"
        type="password"
        autocomplete="new-password"
        aria-describedby="register-password-hint"
        minlength="8"
        maxlength="128"
        required
        :disabled="account.busy"
      />
    </label>
    <small id="register-password-hint" class="muted"
      >Не менее 8 символов. Используйте буквы, цифры и знаки.</small
    >
    <p class="field-hint">После регистрации появится ваш внутренний лицевой счёт и история обращений.</p>
    <p class="field-hint">
      <a href="/privacy" target="_blank" rel="noopener">Политика обработки персональных данных</a>
      · <a href="/consent" target="_blank" rel="noopener">Текст согласия</a>
    </p>
    <label class="service-choice">
      <input v-model="agreed" type="checkbox" required :disabled="account.busy" />
      <span>Даю согласие на обработку персональных данных</span>
    </label>
    <button class="button primary" type="submit" :disabled="account.busy || !draft.address || !agreed">
      Создать личный кабинет
    </button>
  </form>
</template>

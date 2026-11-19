<script setup lang="ts">
import { ref } from 'vue'
import AccountDetails, { type AccountDraft } from './AccountDetails.vue'
import { useResidentAccount } from './useResidentAccount'

const emit = defineEmits<{ completed: [] }>()
const account = useResidentAccount()
const username = ref('')
const password = ref('')
const draft = ref<AccountDraft>({ full_name: '', email: '', address: null, services: [] })
async function submit() {
  if (!draft.value.address) return
  if (
    await account.register({
      username: username.value.trim(),
      password: password.value,
      full_name: draft.value.full_name.trim(),
      email: draft.value.email.trim(),
      building_id: draft.value.address.id,
      services: draft.value.services,
    })
  ) {
    password.value = ''
    emit('completed')
  }
}
</script>

<template>
  <form class="stack" @submit.prevent="submit">
    <AccountDetails v-model="draft" :disabled="account.busy" />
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
    <button class="button primary" type="submit" :disabled="account.busy || !draft.address">
      Создать личный кабинет
    </button>
  </form>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import RegisterForm from '../features/account/RegisterForm.vue'
import { useResidentAccount } from '../features/account/useResidentAccount'
import '../styles/account.css'

const account = useResidentAccount()
const route = useRoute()
const router = useRouter()
const mode = ref<'login' | 'register'>('login')
const username = ref('')
const password = ref('')
function completed() {
  const next = route.query.next
  void router.replace(typeof next === 'string' && /^\/(?:report\/[^/?]+)?$/.test(next) ? next : '/account')
}
async function signIn() {
  if (await account.signIn(username.value.trim(), password.value)) {
    password.value = ''
    completed()
  }
}
function changeMode(value: 'login' | 'register') {
  mode.value = value
  account.error = ''
  password.value = ''
}
</script>

<template>
  <section class="page-container account-auth">
    <div class="account-intro">
      <h1>Дом под<br />контролем.</h1>
      <p>Работы по вашему адресу, подключённые услуги и обращения — в одном кабинете.</p>
    </div>
    <div class="panel auth-panel">
      <h2>Личный кабинет</h2>
      <div class="auth-switch" aria-label="Вход и регистрация">
        <button
          type="button"
          :aria-pressed="mode === 'login'"
          :disabled="account.busy"
          @click="changeMode('login')"
        >
          Вход
        </button>
        <button
          type="button"
          :aria-pressed="mode === 'register'"
          :disabled="account.busy"
          @click="changeMode('register')"
        >
          Регистрация
        </button>
      </div>
      <p v-if="account.error" role="alert" class="notice error">{{ account.error }}</p>
      <RegisterForm v-if="mode === 'register'" @completed="router.replace('/account')" />
      <form v-else class="stack" @submit.prevent="signIn">
        <label class="field" for="resident-login"
          >Логин
          <input
            id="resident-login"
            v-model="username"
            autocomplete="username"
            required
            :disabled="account.busy"
          />
        </label>
        <label class="field" for="resident-password"
          >Пароль
          <input
            id="resident-password"
            v-model="password"
            type="password"
            autocomplete="current-password"
            required
            :disabled="account.busy"
          />
        </label>
        <button class="button primary" type="submit" :disabled="account.busy">Войти</button>
      </form>
    </div>
  </section>
</template>

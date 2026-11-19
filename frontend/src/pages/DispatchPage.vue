<script setup lang="ts">
import { onMounted, ref } from 'vue'
import DispatchWorkspace from '../features/dispatch/DispatchWorkspace.vue'
import { useStaff } from '../features/dispatch/useStaff'
import '../styles/dispatch.css'
import '../styles/filters.css'
import '../styles/details.css'
import '../styles/sign-in.css'
import '../styles/queue-mobile.css'

const session = useStaff()
const username = ref('')
const password = ref('')
async function signIn() {
  await session.signIn(username.value, password.value)
  password.value = ''
}
onMounted(() => session.check())
</script>

<template>
  <DispatchWorkspace v-if="session.staff" />
  <section v-else class="page-container narrow sign-in-page">
    <div class="panel sign-in-panel">
      <h1>Вход в диспетчерскую</h1>
      <p v-if="session.authRequired" class="notice warning">Сессия закончилась. Войдите снова.</p>
      <p v-if="session.error" role="alert" class="notice error">
        {{ session.error }}
      </p>
      <form class="stack" @submit.prevent="signIn">
        <label class="field" for="login-username">
          Имя пользователя
          <input
            id="login-username"
            v-model="username"
            autocomplete="username"
            required
            :disabled="session.loading"
          />
        </label>
        <label class="field" for="login-password">
          Пароль
          <input
            id="login-password"
            v-model="password"
            type="password"
            autocomplete="current-password"
            required
            :disabled="session.loading"
          />
        </label>
        <button id="login-submit" class="button primary" type="submit" :disabled="session.loading">
          Войти
        </button>
      </form>
    </div>
  </section>
</template>

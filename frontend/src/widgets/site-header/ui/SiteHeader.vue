<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { useResidentAccount, useStaff } from '@/entities/session'

const account = useResidentAccount()
const session = useStaff()
const route = useRoute()
const dispatchSignedIn = computed(
  () => !!session.staff && route.matched.some(({ path }) => path === '/dispatch'),
)
const home = computed(() => {
  if (dispatchSignedIn.value) return '/dispatch'
  return account.profile ? '/account' : '/'
})
</script>

<template>
  <header class="site-header">
    <div class="topbar">
      <RouterLink :to="home" class="brand">
        <span class="brand-mark" aria-hidden="true"><i></i><i></i><i></i></span>
        <span>Тепловая справочная<small>Коммунальные услуги вашего дома</small></span>
      </RouterLink>
      <nav aria-label="Разделы приложения">
        <RouterLink v-if="account.profile" to="/account">Личный кабинет</RouterLink>
        <RouterLink v-else-if="!dispatchSignedIn" to="/login">Войти</RouterLink>
        <RouterLink v-if="!account.profile" to="/dispatch">Диспетчерская</RouterLink>
      </nav>
    </div>
  </header>
</template>

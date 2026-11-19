<script setup lang="ts">
import { useResidentAccount } from '@/entities/session'
const account = useResidentAccount()
</script>

<template>
  <header class="site-header">
    <div class="topbar">
      <RouterLink to="/" class="brand">
        <span class="brand-mark" aria-hidden="true"><i></i><i></i><i></i></span>
        <span>Тепловая справочная<small>Коммунальные услуги вашего дома</small></span>
      </RouterLink>
      <nav aria-label="Разделы приложения">
        <RouterLink v-if="account.profile" to="/">Жителям</RouterLink>
        <RouterLink v-if="account.profile" to="/account">Личный кабинет</RouterLink>
        <RouterLink v-else to="/login">Войти</RouterLink>
        <RouterLink to="/dispatch">Диспетчерская</RouterLink>
      </nav>
    </div>
  </header>
</template>

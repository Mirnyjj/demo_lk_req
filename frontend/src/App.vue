<script setup lang="ts">
import { useResidentAccount } from './features/account/useResidentAccount'
const account = useResidentAccount()
</script>

<template>
  <a class="skip-link" href="#main">К основному содержимому</a>
  <header class="site-header">
    <div class="topbar">
      <RouterLink to="/" class="brand">
        <span class="brand-mark" aria-hidden="true"><i></i><i></i><i></i></span>
        <span>Тепловая справочная<small>Коммунальные услуги вашего дома</small></span>
      </RouterLink>
      <nav aria-label="Разделы приложения">
        <RouterLink to="/">Жителям</RouterLink>
        <RouterLink v-if="account.profile" to="/account">Личный кабинет</RouterLink>
        <RouterLink v-else to="/login">Войти</RouterLink>
        <RouterLink to="/dispatch">Диспетчерская</RouterLink>
      </nav>
    </div>
  </header>
  <main id="main" tabindex="-1" class="site-main"><RouterView /></main>
  <footer class="site-footer">
    <span>Тепловая справочная</span>
    <span>Сообщения жителей и информация о работах</span>
  </footer>
</template>

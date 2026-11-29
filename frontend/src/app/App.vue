<script setup lang="ts">
import { SiteHeader } from '@/widgets/site-header'
</script>

<template>
  <a class="skip-link" href="#main">К основному содержимому</a>
  <SiteHeader />
  <main id="main" tabindex="-1" class="site-main"><RouterView /></main>
  <footer class="site-footer">
    <span>Тепловая справочная</span>
    <span>Сообщения жителей и информация о работах</span>
    <RouterLink to="/privacy">Политика обработки персональных данных</RouterLink>
  </footer>
</template>

<template>
  <a class="skip-link" href="#main">К основному содержимому</a>
  <header class="site-header">
    <div class="topbar">
      <RouterLink to="/" class="brand">
        <span class="brand-mark" aria-hidden="true"><i></i><i></i><i></i></span>
        <span>Тепловая<br />справочная</span>
      </RouterLink>
      <nav aria-label="Разделы приложения">
        <RouterLink to="/">Жителям</RouterLink>
        <RouterLink to="/dispatch">Диспетчерская</RouterLink>
      </nav>
    </div>
  </header>
  <main id="main" tabindex="-1" class="site-main"><RouterView /></main>
</template>

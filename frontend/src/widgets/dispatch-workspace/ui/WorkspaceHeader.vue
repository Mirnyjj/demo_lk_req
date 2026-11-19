<script setup lang="ts">
import { useStaff } from '@/entities/session'

defineProps<{ connected: boolean }>()
const staff = useStaff()
</script>

<template>
  <header class="workspace-header">
    <div>
      <h1>Диспетчерская</h1>
      <p class="muted">
        {{ staff.staff?.name || staff.staff?.username }} ·
        {{ staff.staff?.role === 'ADMIN' ? 'Администратор' : 'Диспетчер' }}
      </p>
    </div>
    <div class="actions">
      <span class="connection" :class="{ online: connected }">{{
        connected ? 'Обновляется автоматически' : 'Восстанавливаем соединение…'
      }}</span>
      <button class="button secondary" type="button" :disabled="staff.loading" @click="staff.signOut">
        Выйти
      </button>
    </div>
  </header>
  <p v-if="staff.error" class="notice error" role="alert">{{ staff.error }}</p>
</template>

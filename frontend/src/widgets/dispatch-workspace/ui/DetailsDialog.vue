<script setup lang="ts">
import { nextTick, ref, watch } from 'vue'
import type { Repair, View } from '@/shared/api'
import IncidentDetail from './IncidentDetail.vue'
import ReportDetail from './ReportDetail.vue'
import { RepairEditor } from '@/features/dispatch-actions'
import type { Row } from '../model/useQueue'

const props = defineProps<{
  open: boolean
  creating: boolean
  detail: Row | null
  loading: boolean
  error: string
}>()
const emit = defineEmits<{
  close: []
  select: [view: View, id: string]
  refresh: []
  saved: [repair: Repair]
}>()
const dialog = ref<HTMLDialogElement>()
watch(
  () => props.open,
  async (open) => {
    await nextTick()
    if (open && !dialog.value?.open) dialog.value?.showModal()
    else if (!open && dialog.value?.open) dialog.value?.close()
  },
  { immediate: true },
)
</script>

<template>
  <dialog ref="dialog" class="details-dialog" aria-labelledby="details-dialog-title" @close="emit('close')">
    <header class="dialog-header">
      <strong id="details-dialog-title">{{ creating ? 'Реестр ремонтов' : 'Карточка' }}</strong>
      <button type="button" class="icon-button" aria-label="Закрыть карточку" @click="dialog?.close()">
        ×
      </button>
    </header>
    <div class="dialog-body">
      <p v-if="loading && !detail && !creating" role="status">Загружаем карточку…</p>
      <p v-if="error" class="notice error" role="alert">{{ error }}</p>
      <RepairEditor
        v-if="creating || (detail && 'status' in detail)"
        :key="creating ? 'new' : detail?.id"
        :repair="!creating && detail && 'status' in detail ? detail : null"
        @refresh="emit('refresh')"
        @saved="emit('saved', $event)"
      />
      <ReportDetail
        v-else-if="detail && 'address' in detail"
        :key="detail.id"
        :report="detail"
        @refresh="emit('refresh')"
        @incident="emit('select', 'incidents', $event)"
        @repair="emit('select', 'repairs', $event)"
      />
      <IncidentDetail
        v-else-if="detail && 'active_buildings' in detail"
        :key="detail.id"
        :incident="detail"
        @refresh="emit('refresh')"
        @incident="emit('select', 'incidents', $event)"
        @repair="emit('select', 'repairs', $event)"
      />
    </div>
  </dialog>
</template>

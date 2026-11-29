<script setup lang="ts">
import { ref, useId } from 'vue'

const title = 'Тепловая карта обращений'
const target = useId()
const panel = ref<HTMLElement>()
const dialog = ref<HTMLDialogElement>()
const expanded = ref(false)
const panelHeight = ref(0)

function expand() {
  if (!dialog.value || !panel.value) return
  panelHeight.value = panel.value.offsetHeight
  dialog.value.showModal()
  expanded.value = true
}
</script>

<template>
  <section
    ref="panel"
    class="panel map-panel"
    :aria-label="title"
    :style="expanded ? { minHeight: `${panelHeight}px` } : undefined"
  >
    <header class="map-heading">
      <h2>{{ title }}</h2>
      <button
        type="button"
        class="button secondary"
        aria-label="Развернуть карту на весь экран"
        aria-haspopup="dialog"
        @click="expand"
      >
        На весь экран
      </button>
    </header>
    <dialog ref="dialog" class="map-fullscreen" :aria-label="title" @close="expanded = false">
      <div :id="target" class="panel map-fullscreen-panel">
        <header class="map-heading">
          <h2>{{ title }}</h2>
          <button
            type="button"
            class="icon-button"
            aria-label="Закрыть полноэкранную карту"
            autofocus
            @click="dialog?.close()"
          >
            ×
          </button>
        </header>
      </div>
    </dialog>
    <Teleport :to="`#${target}`" :disabled="!expanded" defer>
      <div class="map-content"><slot /></div>
    </Teleport>
  </section>
</template>

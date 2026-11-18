<script setup lang="ts">
import { computed, onBeforeUnmount, ref, useId, watch } from 'vue'
import { findAddresses, type Address } from '../../shared/publicApi'

defineProps<{ disabled?: boolean; label?: string }>()
const selected = defineModel<Address | null>({ required: true })
const id = useId()
const text = ref(selected.value?.label || '')
const matches = ref<Address[]>([])
const input = ref<HTMLInputElement>()
const state = ref<'idle' | 'loading' | 'ready' | 'error'>('idle')
const open = ref(false)
const active = ref(-1)
const showList = computed(() => open.value && matches.value.length > 0)
let timer: ReturnType<typeof setTimeout>
let controller: AbortController | undefined

function reset() {
  clearTimeout(timer)
  controller?.abort()
  matches.value = []
  active.value = -1
  state.value = 'idle'
}

watch(selected, (value) => {
  if (value) text.value = value.label
})
function search(value: string) {
  open.value = true
  text.value = value
  selected.value = null
  reset()
  const query = value.trim()
  if (query.length < 2) return
  state.value = 'loading'
  timer = setTimeout(async () => {
    const pending = new AbortController()
    controller = pending
    try {
      const results = await findAddresses(query, pending.signal)
      if (pending.signal.aborted) return
      matches.value = results
      state.value = 'ready'
    } catch {
      if (!pending.signal.aborted) state.value = 'error'
    }
  }, 250)
}
function clearAddress() {
  search('')
  input.value?.focus()
}
function choose(address: Address) {
  reset()
  selected.value = address
  text.value = address.label
  open.value = false
}
function keydown(event: KeyboardEvent) {
  if (event.key === 'Escape') {
    open.value = false
    active.value = -1
  } else if (matches.value.length && ['ArrowDown', 'ArrowUp'].includes(event.key)) {
    event.preventDefault()
    open.value = true
    const last = matches.value.length - 1
    active.value =
      event.key === 'ArrowDown'
        ? active.value === last
          ? 0
          : active.value + 1
        : active.value <= 0
          ? last
          : active.value - 1
    document.getElementById(`${id}-option-${active.value}`)?.scrollIntoView?.({ block: 'nearest' })
  } else if (event.key === 'Enter' && showList.value && active.value >= 0) {
    event.preventDefault()
    choose(matches.value[active.value])
  }
}

onBeforeUnmount(reset)
</script>

<template>
  <div class="address-search">
    <label :for="id">{{ label || 'Адрес дома' }}</label>
    <div class="address-input">
      <input
        :id="id"
        ref="input"
        :value="text"
        :disabled="disabled"
        :aria-expanded="showList"
        :aria-controls="id + '-list'"
        :aria-activedescendant="showList && active >= 0 ? id + '-option-' + active : undefined"
        :aria-describedby="id + '-status'"
        role="combobox"
        aria-autocomplete="list"
        autocomplete="off"
        placeholder="Введите улицу и номер дома"
        @input="search(($event.target as HTMLInputElement).value)"
        @focus="open = true"
        @blur="open = false"
        @keydown="keydown"
      />
      <button
        v-if="text && !disabled"
        type="button"
        class="icon-button clear-address"
        aria-label="Очистить адрес"
        @click="clearAddress"
      >
        ×
      </button>
    </div>
    <ul
      v-show="showList"
      :id="id + '-list'"
      class="suggestions"
      role="listbox"
      :aria-label="label || 'Адрес дома'"
    >
      <li
        v-for="(address, index) in matches"
        :id="id + '-option-' + index"
        :key="address.id"
        role="option"
        :aria-selected="active === index"
        @mousedown.prevent
        @click="choose(address)"
      >
        <strong>{{ address.label }}</strong>
        <small>{{ address.district }}</small>
      </li>
    </ul>
    <div :id="id + '-status'" class="field-hint" role="status">
      <span v-if="state === 'loading'">Ищем адрес…</span>
      <span v-else-if="state === 'error'"
        >Поиск временно недоступен. Измените запрос и попробуйте снова.</span
      >
      <span v-else-if="state === 'ready' && !matches.length"
        >Дом не найден. Доступны адреса из справочника демогорода.</span
      >
      <span v-else-if="showList">Подсказок {{ matches.length }}</span>
    </div>
  </div>
</template>

<script setup lang="ts">
import './address.css'
import { computed, nextTick, ref, useId, watch } from 'vue'
import type { Address, AddressSuggestion } from '@/shared/api'
import { useAddressSuggestions } from '../model/useAddressSuggestions'

const props = defineProps<{ disabled?: boolean; label?: string; catalogOnly?: boolean }>()
const selected = defineModel<Address | null>({ required: true })
const id = useId()
const text = ref(selected.value?.label || '')
const input = ref<HTMLInputElement>()
const open = ref(false)
const active = ref(-1)
const { matches, state, error, search: searchSuggestions, resolve } = useAddressSuggestions()
const showList = computed(() => open.value && matches.value.length > 0)
let enteringQuery = false

watch(selected, (value) => {
  if (value || !enteringQuery) text.value = value?.label || ''
  enteringQuery = false
})
function search(value: string) {
  open.value = true
  text.value = value
  enteringQuery = selected.value !== null
  selected.value = null
  active.value = -1
  searchSuggestions(value, props.catalogOnly)
}
function clearAddress() {
  search('')
  input.value?.focus()
}
async function choose(address: AddressSuggestion) {
  active.value = -1
  text.value = address.label
  open.value = false
  const resolved = await resolve(address)
  if (resolved) {
    selected.value = resolved
    await nextTick()
    text.value = selected.value?.label || ''
  }
}
function keydown(event: KeyboardEvent) {
  if (event.key === 'Escape') {
    if (showList.value) event.preventDefault()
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
  } else if (event.key === 'Enter' && showList.value) {
    event.preventDefault()
    if (active.value >= 0) void choose(matches.value[active.value])
  }
}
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
        :key="address.id === null ? address.suggestion : address.id"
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
      <span v-else-if="state === 'loadingExternal'">Ищем дополнительные адреса…</span>
      <span v-else-if="state === 'resolving'">Уточняем адрес дома…</span>
      <span v-else-if="state === 'error'">
        {{ matches.length ? 'Дополнительный поиск недоступен. Можно выбрать адрес из подсказок.' : error }}
      </span>
      <template v-else-if="state === 'ready' && !matches.length">
        <slot name="not-found"><span>Дом не найден.</span></slot>
      </template>
      <span v-else-if="showList">Подсказок {{ matches.length }}</span>
    </div>
  </div>
</template>

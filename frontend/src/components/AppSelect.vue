<script setup lang="ts" generic="T extends string | null">
import { computed, onMounted, ref, shallowRef, useTemplateRef, type ComponentPublicInstance } from 'vue'
import '../styles/ui-select.css'
import Select from './ui/select/Select.vue'
import SelectContent from './ui/select/SelectContent.vue'
import SelectItem from './ui/select/SelectItem.vue'
import SelectTrigger from './ui/select/SelectTrigger.vue'
import SelectValue from './ui/select/SelectValue.vue'

const props = defineProps<{
  options: readonly { value: T; label: string; disabled?: boolean }[]
  disabled?: boolean
  required?: boolean
  id?: string
  placeholder?: string
  ariaLabel?: string
}>()
const model = defineModel<T>({ required: true })
const open = ref(false)
const trigger = useTemplateRef<ComponentPublicInstance>('trigger')
const portalTo = shallowRef<HTMLElement>()

const key = (value: T) => (value === null ? 'null' : `value:${value}`)
const selected = computed(() => props.options.find((option) => option.value === model.value))

onMounted(() => {
  portalTo.value = (trigger.value?.$el as HTMLElement | undefined)?.closest('dialog') ?? undefined
})

function select(value: unknown) {
  const option = props.options.find((item) => key(item.value) === value)
  if (!props.disabled && option && !option.disabled) model.value = option.value
}
</script>

<template>
  <Select
    v-model:open="open"
    :model-value="selected ? key(selected.value) : null"
    :disabled="disabled"
    :required="required"
    @update:model-value="select"
  >
    <SelectTrigger :id="id" ref="trigger" :aria-label="ariaLabel" class="app-select-trigger">
      <SelectValue :placeholder="placeholder" />
    </SelectTrigger>
    <SelectContent
      class="app-select-content"
      :portal-to="portalTo"
      :body-lock="false"
      @escape-key-down.prevent="open = false"
    >
      <SelectItem
        v-for="option in options"
        :key="key(option.value)"
        :value="key(option.value)"
        :disabled="option.disabled"
      >
        {{ option.label }}
      </SelectItem>
    </SelectContent>
  </Select>
</template>

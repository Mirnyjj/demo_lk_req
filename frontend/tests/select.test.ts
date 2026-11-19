import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/vue'
import { afterEach, expect, it } from 'vitest'
import { defineComponent, ref } from 'vue'
import AppSelect from '../src/shared/ui/select/AppSelect.vue'

afterEach(cleanup)

const options = [
  { value: null, label: 'Автоматически' },
  { value: '0', label: 'Нулевой уровень' },
  { value: '', label: 'Пустой код' },
  { value: 'null', label: 'Текстовый код' },
  { value: 'X', label: 'Недоступный уровень', disabled: true },
]

it('различает null, ноль, пустую строку и буквальный строковый идентификатор', async () => {
  const model = ref<string | null>(null)
  const harness = defineComponent({
    components: { AppSelect },
    setup: () => ({ model, options }),
    template: '<AppSelect v-model="model" :options="options" aria-label="Уровень" />',
  })
  render(harness)

  for (const { value, label } of options.filter(({ disabled }) => !disabled).reverse()) {
    await fireEvent.keyDown(screen.getByRole('combobox', { name: 'Уровень' }), { key: 'Enter' })
    await fireEvent.keyDown(await screen.findByRole('option', { name: label }), { key: 'Enter' })
    await waitFor(() => expect(model.value).toBe(value))
    await waitFor(() => expect(screen.queryByRole('listbox')).toBeNull())
  }

  await fireEvent.keyDown(screen.getByRole('combobox', { name: 'Уровень' }), { key: 'Enter' })
  await fireEvent.keyDown(await screen.findByRole('option', { name: 'Недоступный уровень' }), {
    key: 'Enter',
  })
  expect(model.value).toBeNull()
  expect(screen.getByRole('listbox')).toBeTruthy()
})

it('не открывает отключённое поле', async () => {
  render(AppSelect, { props: { modelValue: null, options, disabled: true, ariaLabel: 'Уровень' } })
  const trigger = screen.getByRole<HTMLButtonElement>('combobox', { name: 'Уровень' })
  expect(trigger.disabled).toBe(true)
  await fireEvent.keyDown(trigger, { key: 'Enter' })
  expect(screen.queryByRole('listbox')).toBeNull()
})

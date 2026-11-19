import { cleanup, fireEvent, screen, waitFor } from '@testing-library/vue'
import { afterEach, expect, it, vi } from 'vitest'
import type { Repair } from '../src/shared/api'
import { chooseHouse, chooseStatus, editor, houses, repair, save } from './repair-address-fixtures'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

it('сохраняет выбранный дом без второй кнопки добавления', async () => {
  const { view } = editor(null)
  await fireEvent.update(screen.getByLabelText('Публичное описание'), repair.description)
  await fireEvent.update(screen.getByLabelText('Источник сведений'), repair.source)
  await chooseHouse('Солнечная')
  await save()
  await waitFor(() => expect(view.emitted('saved')).toHaveLength(1))
  expect(view.emitted<Repair[]>('saved')[0]?.[0]?.building_ids).toEqual([1])
  expect(screen.getByRole('combobox', { name: 'Добавить дом' })).toHaveProperty('value', '')
})

it('сохраняет дома при смене статуса, без дублей и с явным удалением', async () => {
  const { view } = editor(repair)
  await fireEvent.click(screen.getByRole('button', { name: /Изменить/ }))
  await chooseHouse('Солнечная')
  expect(screen.getAllByRole('button', { name: 'Убрать ' + houses[0].label })).toHaveLength(1)
  await chooseHouse('Еловая')
  await chooseStatus('Запланирован')
  await chooseStatus('Активен')
  await fireEvent.click(screen.getByRole('button', { name: 'Убрать ' + houses[0].label }))
  await save()
  await waitFor(() => expect(view.emitted('saved')).toHaveLength(1))
  expect(view.emitted<Repair[]>('saved')[0]?.[0]).toMatchObject({ status: 'ACTIVE', building_ids: [2] })
})

it('отмена возвращает сохранённые дома и очищает неподключённый адрес', async () => {
  const { view, writes } = editor(repair)
  await fireEvent.click(screen.getByRole('button', { name: /Изменить/ }))
  await chooseHouse('Новая')
  await save()
  expect(writes).toHaveLength(0)
  expect(view.emitted('saved')).toBeUndefined()
  await fireEvent.click(screen.getByRole('button', { name: 'Отмена' }))
  await fireEvent.click(screen.getByRole('button', { name: /Изменить/ }))
  expect(screen.getByRole('combobox', { name: 'Добавить дом' })).toHaveProperty('value', '')
  await chooseStatus('Активен')
  await save()
  await waitFor(() => expect(view.emitted('saved')).toHaveLength(1))
  expect(view.emitted<Repair[]>('saved')[0]?.[0]?.building_ids).toEqual([1])
})

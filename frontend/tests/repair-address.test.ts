import { cleanup, fireEvent, screen, waitFor } from '@testing-library/vue'
import { afterEach, expect, it, vi } from 'vitest'
import type { Repair } from '../src/shared/api'
import {
  chooseHouse,
  chooseOption,
  chooseStatus,
  editor,
  houses,
  openSelect,
  repair,
  save,
} from './repair-address-fixtures'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

it('сохраняет выбранный дом без второй кнопки добавления', async () => {
  const { view } = editor(null)
  await fireEvent.update(screen.getByLabelText('Публичное описание'), repair.description)
  await fireEvent.update(screen.getByLabelText('Источник сведений'), repair.source)
  await chooseHouse('Солнечная')
  await chooseOption('Услуга', 'Отопление')
  await save()
  await waitFor(() => expect(view.emitted('saved')).toHaveLength(1))
  expect(view.emitted<Repair[]>('saved')[0]?.[0]?.building_ids).toEqual([1])
  expect(screen.getByRole('combobox', { name: 'Добавить дом' })).toHaveProperty('value', '')
})

it('предлагает после выбора дома только подключённые услуги и сохраняет черновик с адресом', async () => {
  const { view, writes } = editor(null)
  await fireEvent.update(screen.getByLabelText('Публичное описание'), repair.description)
  await fireEvent.update(screen.getByLabelText('Источник сведений'), repair.source)
  expect(screen.getByRole('combobox', { name: 'Услуга' })).toHaveProperty('disabled', true)
  await save()
  expect(writes).toHaveLength(0)
  await chooseHouse('Новая')
  await openSelect('Услуга')
  expect(await screen.findAllByRole('option')).toHaveLength(1)
  await fireEvent.keyDown(screen.getByRole('option', { name: 'Электроэнергия' }), { key: 'Enter' })
  await waitFor(() => expect(screen.queryByRole('listbox')).toBeNull())
  await save()
  await waitFor(() => expect(view.emitted('saved')).toHaveLength(1))
  expect(view.emitted<Repair[]>('saved')[0]?.[0]).toMatchObject({ service: 'POWER', building_ids: [3] })
})

it('при добавлении дома предлагает общие услуги и сохраняет оба адреса', async () => {
  const { view, writes } = editor(null)
  await fireEvent.update(screen.getByLabelText('Публичное описание'), repair.description)
  await fireEvent.update(screen.getByLabelText('Источник сведений'), repair.source)
  await chooseHouse('Солнечная')
  await chooseOption('Услуга', 'Горячая вода')
  await chooseHouse('Еловая')
  expect(screen.getByRole('button', { name: 'Создать черновик' })).toHaveProperty('disabled', true)
  await save()
  expect(writes).toHaveLength(0)
  await chooseOption('Услуга', 'Отопление')
  await save()
  await waitFor(() => expect(view.emitted('saved')).toHaveLength(1))
  expect(view.emitted<Repair[]>('saved')[0]?.[0]).toMatchObject({ service: 'HEATING', building_ids: [1, 2] })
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

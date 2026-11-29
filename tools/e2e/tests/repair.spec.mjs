import { randomUUID } from 'node:crypto';
import { existsSync } from 'node:fs';
import { test, expect } from '@playwright/test';

const envFile = new URL('../../../.env', import.meta.url);
if (existsSync(envFile)) process.loadEnvFile(envFile);

async function signIn(request) {
  const username = process.env.DEMO_DISPATCHER1_USERNAME;
  const password = process.env.DEMO_DISPATCHER1_PASSWORD;
  if (!username || !password) throw new Error('Set the demo dispatcher credentials.');
  const session = await request.get('/api/v1/public/session');
  expect(session.ok()).toBe(true);
  const { csrf_token } = await session.json();
  const login = await request.post('/api/v1/session/login', {
    data: { username, password },
    headers: { 'X-CSRFToken': csrf_token },
  });
  expect(login.ok()).toBe(true);
}

async function saveRepair(page, button, method) {
  const saved = page.waitForResponse(response =>
    response.url().includes('/api/v1/dispatch/repairs') && response.request().method() === method);
  await button.click();
  const response = await saved;
  expect(response.status()).toBe(method === 'POST' ? 201 : 200);
  return response.json();
}

test('the dispatcher completes a newly activated repair with the suggested completion time', async ({ page }) => {
  await signIn(page.request);
  await page.goto('/dispatch');
  await page.getByRole('button', { name: 'Ремонты', exact: true }).click();
  await page.getByRole('button', { name: 'Новый ремонт' }).click();
  const dialog = page.getByRole('dialog');
  const service = dialog.getByRole('combobox', { name: 'Услуга', exact: true });
  await expect(service).toBeDisabled();
  const description = `Сквозная проверка ремонта ${randomUUID()}`;
  await dialog.getByLabel('Публичное описание').fill(description);
  await dialog.getByLabel('Источник сведений').fill('Проверка стенда');
  await dialog.getByRole('combobox', { name: 'Добавить дом' }).fill('Солнечная');
  await dialog.getByRole('option').filter({ hasText: 'Солнечная' }).first().click();
  await expect(dialog.getByRole('button', { name: 'Создать черновик' })).toBeDisabled();
  await service.click();
  await dialog.getByRole('option', { name: 'Горячая вода', exact: true }).click();
  await service.click();
  await dialog.getByRole('option', { name: 'Отопление', exact: true }).click();
  const draft = await saveRepair(page, dialog.getByRole('button', { name: 'Создать черновик' }), 'POST');
  expect(draft.status).toBe('DRAFT');
  expect(draft.service).toBe('HEATING');
  expect(draft.building_ids).toHaveLength(1);
  expect(draft.buildings).toHaveLength(1);
  expect(draft.buildings[0].services).toContain('HEATING');
  await page.keyboard.press('Escape');
  await expect(dialog).toBeHidden();
  await page.reload();
  await page.getByRole('button', { name: 'Ремонты', exact: true }).click();
  await page.getByRole('button', { name: description, exact: true }).click();
  await expect(dialog.getByText(draft.buildings[0].label, { exact: true })).toBeVisible();

  const edit = dialog.getByRole('button', { name: /Изменить/ });
  const save = dialog.getByRole('button', { name: 'Сохранить изменения' });
  const status = dialog.getByRole('combobox', { name: 'Статус', exact: true });
  await edit.click();
  await status.press('Enter');
  const list = dialog.getByRole('listbox');
  await expect(list).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(list).toBeHidden();
  await expect(dialog).toBeVisible();
  await expect(status).toBeFocused();
  await status.click();
  await list.getByRole('option', { name: 'Активен', exact: true }).click();
  const active = await saveRepair(page, save, 'PATCH');
  expect(active.status).toBe('ACTIVE');
  expect(active.version).toBe(draft.version + 1);
  expect(active.building_ids).toEqual(draft.building_ids);

  await edit.click();
  await status.click();
  await list.getByRole('option', { name: 'Завершён', exact: true }).click();
  const actualTime = dialog.getByLabel(/Фактическое завершение/);
  const suggestedTime = await actualTime.inputValue();
  expect(suggestedTime).not.toBe('');
  expect(await actualTime.evaluate(input => input.checkValidity())).toBe(true);
  const completion = Date.parse(`${suggestedTime}+04:00`);
  expect(completion).toBeGreaterThanOrEqual(Date.parse(active.activated_at));
  const completed = await saveRepair(page, save, 'PATCH');
  expect(completed.status).toBe('COMPLETED');
  expect(completed.version).toBe(active.version + 1);
  expect(Date.parse(completed.actual_completed_at)).toBe(completion);

  const detail = await page.request.get(`/api/v1/dispatch/repairs/${draft.id}`);
  expect(detail.ok()).toBe(true);
  expect(await detail.json()).toMatchObject({ id: draft.id, status: 'COMPLETED', version: completed.version, building_ids: draft.building_ids });
  await page.keyboard.press('Escape');
  await expect(dialog).toBeHidden();
  const row = page.getByRole('row').filter({ has: page.getByRole('button', { name: description }) });
  await expect(row.getByRole('cell', { name: 'Завершён', exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'Новый ремонт' }).click();
  await expect(dialog.getByLabel('Публичное описание')).toHaveValue('');
  await expect(dialog.getByLabel('Источник сведений')).toHaveValue('');
  await expect(dialog.getByRole('combobox', { name: 'Добавить дом' })).toHaveValue('');
});

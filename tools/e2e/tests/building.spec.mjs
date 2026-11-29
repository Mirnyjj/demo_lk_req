import { test, expect } from '@playwright/test';
import { readFileSync } from 'node:fs';

const environment = Object.fromEntries(readFileSync(new URL('../../../.env', import.meta.url), 'utf8').split(/\r?\n/).filter(line => line.includes('=')).map(line => { const index = line.indexOf('='); return [line.slice(0, index), line.slice(index + 1)]; }));

test('the dispatcher adds a serviced address that becomes searchable', async ({ page }) => {
  const session = await page.request.get('/api/v1/public/session').then(r => r.json());
  const login = await page.request.post('/api/v1/session/login', { data: {
    username: environment.DEMO_DISPATCHER1_USERNAME, password: environment.DEMO_DISPATCHER1_PASSWORD,
  }, headers: { 'X-CSRFToken': session.csrf_token } });
  expect(login.status()).toBe(200);
  await page.goto('/dispatch');
  await page.getByText('Добавить адрес', { exact: true }).click();
  const form = page.getByRole('form', { name: 'Добавление адреса' });
  const street = 'Проверочная ' + crypto.randomUUID().slice(0, 8);
  await form.getByRole('combobox', { name: 'Район', exact: true }).click();
  await page.getByRole('option', { name: 'Северный', exact: true }).click();
  await form.getByLabel('Улица', { exact: true }).fill(street);
  await form.getByLabel('Номер дома', { exact: true }).fill('42');
  await form.getByLabel('Долгота', { exact: true }).fill('50.134');
  await form.getByLabel('Широта', { exact: true }).fill('53.195');
  await form.getByRole('checkbox', { name: 'Электроэнергия', exact: true }).check();
  await expect(form.getByRole('button', { name: 'Сохранить адрес', exact: true })).toBeEnabled();
  await page.route('**/api/v1/dispatch/buildings', route =>
    route.fulfill({ status: 409, json: { code: 'ADDRESS_CONFLICT', message: 'Конфликт адреса' } }),
  );
  await form.getByRole('button', { name: 'Сохранить адрес', exact: true }).click();
  await expect(form.getByRole('alert')).toBeVisible();
  await expect(form.getByLabel('Улица', { exact: true })).toHaveValue(street);
  await expect(form.getByRole('checkbox', { name: 'Электроэнергия', exact: true })).toBeChecked();
  await page.unroute('**/api/v1/dispatch/buildings');
  const saved = page.waitForResponse(r => r.url().endsWith('/dispatch/buildings') && r.request().method() === 'POST');
  await form.getByRole('button', { name: 'Сохранить адрес', exact: true }).click();
  const response = await saved;
  expect([200, 201]).toContain(response.status());
  expect((await response.json()).services).toContain('POWER');
  const result = await page.request.get('/api/v1/public/addresses?' + new URLSearchParams({ q: street })).then(r => r.json());
  expect(result.some(item => item.label.includes(street) && item.services.includes('POWER'))).toBe(true);
  for (const name of ['Улица', 'Номер дома', 'Долгота', 'Широта']) {
    await expect(form.getByLabel(name, { exact: true })).toHaveValue('');
  }
  await expect(form.getByRole('combobox', { name: 'Найти адрес для заполнения' })).toHaveValue('');
  await expect(form.getByRole('checkbox', { name: 'Электроэнергия', exact: true })).not.toBeChecked();
  await expect(form.getByRole('button', { name: 'Сохранить адрес', exact: true })).toBeDisabled();
  const catalog = page.locator('details').filter({ has: page.getByText('Справочник адресов и услуг', { exact: true }) });
  await catalog.getByText('Справочник адресов и услуг', { exact: true }).click();
  await catalog.getByRole('combobox', { name: 'Найти дом в справочнике' }).fill(street);
  await catalog.getByRole('option').filter({ hasText: street }).click();
  const coverage = catalog.getByRole('region', { name: 'Подключённые услуги дома' });
  await expect(coverage.getByRole('listitem')).toHaveCount(1);
  await expect(coverage.getByRole('listitem').filter({ hasText: 'Электроэнергия' })).toBeVisible();
});

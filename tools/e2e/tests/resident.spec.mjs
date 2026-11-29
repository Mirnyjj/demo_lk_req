import { test, expect } from '@playwright/test';
import { consentVersion } from './acceptance-fixtures.mjs';

async function enterReport(page) {
  await registerResident(page);
  await page.goto('/');
  await page.getByLabel('Что случилось?').fill('Нет воды. Сквозная проверка.');
}

async function registerResident(page) {
  const houses = await page.request.get('/api/v1/public/addresses?q=' + encodeURIComponent('Солнечная')).then(r => r.json());
  const session = await page.request.get('/api/v1/public/session').then(r => r.json());
  const username = 'resident_' + crypto.randomUUID().slice(0, 12);
  const result = await page.request.post('/api/v1/resident/register', {
    headers: { 'X-CSRFToken': session.csrf_token }, data: {
      username, password: 'HeatDemo!29Pass', full_name: 'Тестовый Житель', email: username + '@example.test',
      building_id: houses[0].id, services: ['HEATING'], consent_version: consentVersion,
    },
  });
  expect(result.status()).toBe(201);
}

test('resident sends a connected-service report and opens its private status', async ({ page }) => {
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  await enterReport(page);
  const posted = page.waitForResponse(response =>
    response.url().endsWith('/api/v1/public/reports') && response.request().method() === 'POST');
  await page.getByRole('button', { name: 'Отправить сообщение' }).click();
  const response = await posted;
  expect(response.status()).toBe(201);
  const data = await response.json();
  expect(data.service).toBe('HEATING');
  await expect(page).toHaveURL(/\/report\/[^/?]+$/);
  await expect(page.locator('.status-banner[role="status"]')).toBeVisible();
  expect(errors).toEqual([]);
});

test('a lost POST response is retried with the same key and same saved report', async ({ page }) => {
  let firstResult;
  const attempts = [];
  await page.route('**/api/v1/public/reports', async route => {
    const request = route.request();
    attempts.push({ key: request.headers()['idempotency-key'], body: request.postDataJSON() });
    const response = await route.fetch();
    if (attempts.length === 1) {
      firstResult = await response.json();
      expect(response.status()).toBe(201);
      await route.abort('timedout');
    } else {
      expect(response.status()).toBe(200);
      expect((await response.json()).status_url).toBe(firstResult.status_url);
      await route.fulfill({ response });
    }
  });
  await enterReport(page);
  const submit = page.getByRole('button', { name: 'Отправить сообщение' });
  await submit.click();
  const retry = page.getByRole('button', { name: 'Повторить отправку' });
  await expect(retry).toBeEnabled();
  await retry.click();
  await expect(page).toHaveURL(/\/report\/[^/?]+$/);
  expect(attempts).toHaveLength(2);
  expect(attempts[0].key).toBeTruthy();
  expect(attempts[1]).toEqual(attempts[0]);
});

test('the resident edits their address on mobile with keyboard selection', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await registerResident(page);
  await page.goto('/account');
  await page.getByRole('button', { name: 'Адрес и услуги', exact: true }).click();
  const address = page.getByRole('combobox', { name: 'Адрес дома' });
  const suggestions = page.waitForResponse(response => {
    const url = new URL(response.url());
    return url.pathname === '/api/v1/public/addresses' && url.searchParams.get('q') === 'Солнечная';
  });
  await address.fill('Солнечная');
  expect((await suggestions).ok()).toBe(true);
  await expect(page.getByRole('option').first()).toBeVisible();
  await address.press('ArrowDown');
  await address.press('Enter');
  await expect(address).toHaveAttribute('aria-expanded', 'false');
  await page.getByRole('checkbox', { name: 'Отопление', exact: true }).check();
  await page.getByRole('button', { name: 'Сохранить профиль' }).click();
  await page.getByRole('link', { name: 'Новое обращение', exact: true }).click();
  await page.getByLabel('Что случилось?').fill('Нет воды');
  await expect(page.getByRole('button', { name: 'Отправить сообщение' })).toBeEnabled();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
});

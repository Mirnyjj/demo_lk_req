import { test, expect } from '@playwright/test';

async function enterReport(page) {
  await page.goto('/');
  await page.getByRole('combobox', { name: 'Адрес дома' }).fill('Солнечная');
  const option = page.getByRole('option').first();
  await expect(option).toBeVisible();
  await option.click();
  await page.getByLabel('Что случилось?').fill('Нет воды. Сквозная проверка.');
}

test('resident sends an unknown-service report and opens its private status', async ({ page }) => {
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  await enterReport(page);
  const posted = page.waitForResponse(response =>
    response.url().endsWith('/api/v1/public/reports') && response.request().method() === 'POST');
  await page.getByRole('button', { name: 'Отправить сообщение' }).click();
  const response = await posted;
  expect(response.status()).toBe(201);
  const data = await response.json();
  expect(data.service).toBeNull();
  expect(data.public_status).toBe('SERVICE_UNCLEAR');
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

test('the resident form works on a mobile viewport with keyboard selection', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto('/');
  const address = page.getByRole('combobox', { name: 'Адрес дома' });
  await address.fill('Солнечная');
  await expect(page.getByRole('option').first()).toBeVisible();
  await address.press('ArrowDown');
  await address.press('Enter');
  await expect(address).toHaveAttribute('aria-expanded', 'false');
  await page.getByLabel('Что случилось?').fill('Нет воды');
  await expect(page.getByRole('button', { name: 'Отправить сообщение' })).toBeEnabled();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
});

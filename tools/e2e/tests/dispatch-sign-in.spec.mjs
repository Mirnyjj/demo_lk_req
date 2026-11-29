import { test, expect } from '@playwright/test';
import { signInDispatcher } from './heatmap-fixtures.mjs';

test('a guest opens dispatcher sign-in without unauthorized background requests', async ({ page }) => {
  const residentSignIn = page.getByRole('banner').locator('nav a[href="/login"]');
  const failed = [];
  page.on('response', response => {
    const { pathname } = new URL(response.url());
    if (pathname.startsWith('/api/v1/') && response.status() >= 400) {
      failed.push({ path: pathname, status: response.status() });
    }
  });

  await page.goto('/');
  const session = page.waitForResponse(response => new URL(response.url()).pathname === '/api/v1/session/me');
  await page.getByRole('link', { name: 'Диспетчерская' }).click();
  expect((await session).status()).toBe(204);
  await expect(page.getByLabel('Имя пользователя')).toBeEnabled();
  await expect(residentSignIn).toBeVisible();
  expect(failed).toEqual([]);
  expect((await page.request.get('/api/v1/dispatch/incidents')).status()).toBe(401);
  expect((await page.request.get('/api/v1/resident/profile')).status()).toBe(401);

  await signInDispatcher(page.request);
  await page.reload();
  await expect(page.getByRole('heading', { name: 'Диспетчерская', exact: true })).toBeVisible();
  await expect(residentSignIn).toBeHidden();
  await page.getByRole('banner').getByRole('link', { name: /Тепловая справочная/ }).click();
  await expect(page).toHaveURL(/\/dispatch$/);

  await page.goto('/dispatch/');
  await expect(page.getByRole('heading', { name: 'Диспетчерская', exact: true })).toBeVisible();
  await expect(residentSignIn).toBeHidden();

  await page.getByRole('button', { name: 'Выйти', exact: true }).click();
  await expect(page.getByLabel('Имя пользователя')).toBeEnabled();
  await expect(residentSignIn).toBeVisible();
});

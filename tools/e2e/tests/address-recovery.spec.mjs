import { test, expect } from '@playwright/test';
import { registerAccount } from './acceptance-fixtures.mjs';

test('a local address is selectable and saved while external suggestions are still pending', async ({ page }) => {
  const account = await registerAccount(page.request, { services: ['POWER'] });
  let release;
  const delayed = new Promise(resolve => { release = resolve; });
  await page.route('**/api/v1/public/addresses?**', async route => {
    if (new URL(route.request().url()).searchParams.get('include_external') !== '1') return route.continue();
    await delayed;
    await route.fulfill({ status: 503, json: { code: 'ADDRESS_PROVIDER_UNAVAILABLE', message: 'Provider unavailable' } });
  });
  try {
    await page.goto('/account');
    await page.getByRole('button', { name: 'Адрес и услуги', exact: true }).click();
    const input = page.getByRole('combobox', { name: 'Адрес дома', exact: true });
    await input.fill('Солнечная');
    const local = page.getByRole('option').filter({ hasText: account.address.label }).first();
    await expect(local).toBeVisible({ timeout: 2000 });
    await local.click();
    await page.getByRole('checkbox', { name: 'Электроэнергия', exact: true }).uncheck();
    await page.getByRole('checkbox', { name: 'Отопление', exact: true }).check();
    await page.getByRole('button', { name: 'Сохранить профиль', exact: true }).click();
    await expect(page.getByRole('button', { name: 'Сохранить профиль', exact: true })).toHaveCount(0);
    release();
    await expect(page.locator('.account-card')).toContainText(account.address.label);
    const profile = await page.request.get('/api/v1/resident/profile').then(response => response.json());
    expect(profile.address.id).toBe(account.building_id);
    expect(profile.services).toEqual(['HEATING']);
  } finally { release(); }
});

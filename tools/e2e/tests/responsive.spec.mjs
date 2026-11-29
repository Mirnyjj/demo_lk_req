import { test, expect } from '@playwright/test';

const repair = {
  id: '00000000-0000-0000-0000-000000000009', version: 1,
  service: 'HEATING', type: 'PLANNED', status: 'ACTIVE',
  description: 'Замена участка теплотрассы на Солнечной улице',
  source: 'Диспетчер', building_ids: [1], buildings: [{ id: 1, label: 'Теплогород, ул. Солнечная, 10', services: ['HEATING'] }],
  planned_start: null, eta: null, actual_completed_at: null,
  updated_at: '2026-11-19T06:00:00Z', processed_version: 1,
  processing_failed_version: null, processing_attempts: 0,
};

test('mobile dispatcher reads every row field and opens a card without sideways scrolling', async ({ page }) => {
  // Isolate layout from the database; repair lifecycle is covered against the real API separately.
  await page.route('**/api/v1/**', async route => {
    const path = new URL(route.request().url()).pathname;
    let body;
    if (path.endsWith('/session/me')) body = { id: 1, username: 'dispatcher', name: 'Диспетчер', role: 'DISPATCHER' };
    else if (path.endsWith('/catalog')) body = { districts: [], bbox: [50.13, 53.18, 50.16, 53.20] };
    else if (path.endsWith('/' + repair.id)) body = repair;
    else if (path.endsWith('/repairs')) body = { count: 1, next: null, previous: null, results: [repair] };
    else body = { count: 0, next: null, previous: null, results: [] };
    await route.fulfill({ json: body });
  });
  await page.setViewportSize({ width: 360, height: 800 });
  await page.goto('/dispatch');
  await page.getByRole('button', { name: 'Ремонты', exact: true }).click();
  const table = page.getByRole('region', { name: 'Таблица очереди' });
  await expect(table.getByRole('button', { name: repair.description })).toBeVisible();
  expect(await table.evaluate(element => element.scrollWidth <= element.clientWidth)).toBe(true);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  const opener = table.getByRole('button', { name: repair.description });
  await opener.click();
  const dialog = page.getByRole('dialog');
  await expect(dialog).toBeVisible();
  const bounds = await dialog.boundingBox();
  expect(bounds.x).toBeGreaterThanOrEqual(0);
  expect(bounds.x + bounds.width).toBeLessThanOrEqual(360);
  await page.keyboard.press('Escape');
  await expect(dialog).not.toBeVisible();
  await expect(opener).toBeFocused();
});

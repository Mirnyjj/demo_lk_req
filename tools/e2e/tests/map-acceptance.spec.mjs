import { test, expect } from '@playwright/test';
import { randomUUID } from 'node:crypto';
import { signInDispatcher } from './heatmap-fixtures.mjs';
import { write } from './live-fixtures.mjs';
import { registerAccount, submitReport } from './acceptance-fixtures.mjs';

test('queue and real heatmap share filters, bbox preserves totals, and density errors recover', async ({ page, browser, baseURL }) => {
  await signInDispatcher(page.request);
  const catalog = await page.request.get('/api/v1/dispatch/catalog').then(response => response.json());
  const district = catalog.districts[0];
  const house = await write(page.request, '/api/v1/dispatch/buildings', {
    district_id: district.id, city: district.city, street: 'Карта приёмки ' + randomUUID().slice(0, 8),
    number: '23', longitude: 50.141, latitude: 53.192, services: ['WASTEWATER'],
  });
  const resident = await browser.newContext({ baseURL });
  let reportId;
  try {
    const account = await registerAccount(resident.request, { building_id: house.id, services: ['WASTEWATER'] });
    await submitReport(resident.request, account, 'Не работает канализация. Приёмка карты.');
    await expect.poll(async () => {
      const history = await resident.request.get('/api/v1/resident/reports').then(response => response.json());
      reportId = history.results[0]?.id;
      return history.results[0]?.state;
    }, { timeout: 10000 }).toBe('WAITING_CLUSTER');
  } finally { await resident.close(); }

  await page.goto('/dispatch');
  await page.getByRole('button', { name: 'Сигналы', exact: true }).click();
  await page.locator('.filter-panel summary').click();
  await page.getByRole('combobox', { name: 'Услуга', exact: true }).click();
  await page.getByRole('option', { name: 'Водоотведение', exact: true }).click();
  const mapLoaded = page.waitForResponse(response => {
    const url = new URL(response.url());
    return url.pathname === '/api/v1/dispatch/map' && url.searchParams.get('service') === 'WASTEWATER';
  });
  await page.getByRole('button', { name: 'Карта', exact: true }).click();
  const initial = await (await mapLoaded).json();
  expect(initial.layers.heatmap.features.flatMap(feature => feature.properties.report_ids)).toContain(reportId);
  const map = page.locator('.map-panel');
  await map.locator('summary').click();
  await expect(map.getByRole('button', { name: house.label, exact: true })).toBeVisible();

  async function selectFilter(name, label, key, value) {
    const responseFor = path => page.waitForResponse(response => {
      const url = new URL(response.url());
      return url.pathname === path && url.searchParams.get(key) === value;
    });
    const queueResponse = responseFor('/api/v1/dispatch/reports');
    const mapResponse = responseFor('/api/v1/dispatch/map');
    await page.getByRole('combobox', { name, exact: true }).click();
    await page.getByRole('option', { name: label, exact: true }).click();
    const [queue, mapped] = await Promise.all([queueResponse, mapResponse]);
    expect(queue.ok() && mapped.ok()).toBe(true);
    return [await queue.json(), await mapped.json()];
  }
  let [queue, mapped] = await selectFilter('Район', district.name, 'district_id', String(district.id));
  expect(queue.results.map(report => report.id)).toContain(reportId);
  expect(mapped.layers.heatmap.features.flatMap(feature => feature.properties.report_ids)).toContain(reportId);
  [queue, mapped] = await selectFilter('Статус', 'Ожидает группы', 'state', 'WAITING_CLUSTER');
  expect(queue.results.map(report => report.id)).toContain(reportId);
  expect(mapped.layers.heatmap.features.flatMap(feature => feature.properties.report_ids)).toContain(reportId);
  [queue, mapped] = await selectFilter('Приоритет', 'P1', 'priority', 'P1');
  expect(queue.results.map(report => report.id)).not.toContain(reportId);
  expect(mapped.layers.heatmap.features.flatMap(feature => feature.properties.report_ids)).not.toContain(reportId);
  await page.getByRole('combobox', { name: 'Приоритет', exact: true }).click();
  await page.getByRole('option', { name: 'Все приоритеты', exact: true }).click();
  await expect(map.getByRole('button', { name: house.label, exact: true })).toBeVisible();

  for (const [label, value, key] of [['Период с (Самара)', '2000-01-01T00:00', 'created_from'], ['Период до (Самара)', '2099-12-31T23:59', 'created_to']]) {
    const responseFor = path => page.waitForResponse(response => {
      const url = new URL(response.url());
      return url.pathname === path && !!url.searchParams.get(key);
    });
    const queueResponse = responseFor('/api/v1/dispatch/reports');
    const mapResponse = responseFor('/api/v1/dispatch/map');
    await page.getByLabel(label, { exact: true }).fill(value);
    await page.getByLabel(label, { exact: true }).press('Tab');
    const [listed, mapped] = await Promise.all([queueResponse, mapResponse]);
    expect(new URL(listed.url()).searchParams.get(key)).toBe(new URL(mapped.url()).searchParams.get(key));
    expect((await listed.json()).results.map(report => report.id)).toContain(reportId);
    expect((await mapped.json()).layers.heatmap.features.flatMap(feature => feature.properties.report_ids)).toContain(reportId);
  }
  const count = await page.locator('.queue-heading .pill').textContent();
  const zoomed = page.waitForResponse(response => new URL(response.url()).pathname === '/api/v1/dispatch/map');
  await map.getByRole('button', { name: 'Приблизить карту', exact: true }).click();
  expect((await zoomed).ok()).toBe(true);
  await expect(page.locator('.queue-heading .pill')).toHaveText(count);

  // Exercise the UI failure path; the real density limit is checked on PostgreSQL separately.
  await page.route('**/api/v1/dispatch/map?**', route => route.fulfill({
    status: 400, json: { code: 'MAP_TOO_DENSE', message: 'Density failure for UI acceptance' },
  }));
  await map.getByRole('button', { name: 'Весь город', exact: true }).click();
  await expect(map.getByRole('alert')).toBeVisible();
  await expect(map.locator('.map-items li')).toHaveCount(0);
  await expect(page.locator('.queue-heading .pill')).toHaveText(count);
  await page.unroute('**/api/v1/dispatch/map?**');
  await map.getByRole('button', { name: 'Приблизить карту', exact: true }).click();
  await expect(map.getByRole('alert')).toHaveCount(0);
  await map.getByRole('button', { name: 'Весь город', exact: true }).click();
  await expect(map.getByRole('button', { name: house.label, exact: true })).toBeVisible();
});

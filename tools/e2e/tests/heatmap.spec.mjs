import { test, expect } from '@playwright/test';
import { createHouse, heatPixels, signInDispatcher, submitPowerReport } from './heatmap-fixtures.mjs';

const mapPrefix = '/api/v1/dispatch/map?view=incidents&state=OPEN&service=POWER&bbox=';

async function mapHouses(request, mapPath) {
  const response = await request.get(mapPath);
  expect(response.ok()).toBe(true);
  const data = await response.json();
  return new Map(data.layers.heatmap.features.map(({ properties }) => [properties.building_id, properties]));
}

async function queueService(page, name) {
  await page.getByRole('combobox', { name: 'Услуга', exact: true }).click();
  await page.getByRole('option', { name, exact: true }).click();
}

test('dispatch heatmap warms after three residents report the same house and cools when resolved', async ({ page, baseURL }) => {
  test.setTimeout(75000);
  expect((await page.request.get(mapPrefix + '50.12,53.17,50.17,53.21')).status()).toBe(401);
  await signInDispatcher(page.request);
  const { districts, bbox } = await page.request.get('/api/v1/dispatch/catalog').then(response => response.json());
  const district = districts.find(item => item.name === 'Северный');
  // Keep this run's heat away from reports left at the same coordinates by earlier runs.
  const longitude = bbox[2] + 0.03;
  const mapPath = mapPrefix + `${longitude - 0.005},53.17,${longitude + 0.01},53.21`;
  const house = await createHouse(page.request, district, longitude, ['POWER']);
  const neighbor = await createHouse(page.request, district, longitude + 0.003, ['POWER']);
  const heating = await createHouse(page.request, district, longitude + 0.0015, ['HEATING']);

  // Keep the provider independent of the dispatcher API for this browser scenario.
  await page.route('https://api-maps.yandex.ru/**', route => route.abort());
  await page.goto('/dispatch');
  await page.getByText('Фильтры очереди', { exact: false }).first().click();
  await queueService(page, 'Электроэнергия');
  await page.getByRole('button', { name: 'Карта', exact: true }).click();
  const map = page.getByRole('region', { name: 'Тепловая карта обращений' });
  const canvas = map.locator('canvas.map-heatmap');
  await map.getByText('Дома на карте', { exact: false }).click();
  await expect(map.getByText(house.label, { exact: true })).toBeVisible();
  await expect(map.getByText(neighbor.label, { exact: true })).toBeVisible();
  await expect(map.getByText(heating.label, { exact: true })).toHaveCount(0);
  await expect.poll(async () => (await heatPixels(canvas)).green).toBeGreaterThan(0);
  const baseline = await heatPixels(canvas);
  const initial = await mapHouses(page.request, mapPath);
  expect(initial.get(house.id)).toMatchObject({ report_count: 0, intensity: 0 });
  expect(initial.get(neighbor.id)).toMatchObject({ report_count: 0, intensity: 0 });
  expect(initial.has(heating.id)).toBe(false);

  for (let residents = 0; residents < 3; residents++) {
    await submitPowerReport(baseURL, house.id, mapPath);
  }
  await expect.poll(async () => {
    const active = (await mapHouses(page.request, mapPath)).get(house.id);
    return { reports: active?.report_count, incidents: active?.incident_ids.length };
  }, { timeout: 25000 }).toEqual({ reports: 3, incidents: 1 });
  const active = (await mapHouses(page.request, mapPath)).get(house.id);
  expect(active.intensity).toBe(0.3);
  expect(active.incident_ids).toHaveLength(1);
  expect(new Set(active.report_ids).size).toBe(3);
  await expect.poll(async () => (await heatPixels(canvas)).warm).toBeGreaterThan(baseline.warm);
  expect((await heatPixels(canvas)).green).toBeGreaterThan(0);
  expect((await mapHouses(page.request, mapPath)).get(neighbor.id)).toMatchObject({ report_count: 0, intensity: 0 });

  await map.getByRole('button', { name: house.label, exact: true }).click();
  const dialog = page.getByRole('dialog');
  await expect(dialog.getByRole('heading', { name: house.label, exact: true })).toBeVisible();
  await dialog.getByRole('button', { name: 'Закрыть инцидент', exact: true }).click();
  await dialog.getByLabel('Причина').fill('Электроснабжение восстановлено.');
  const resolved = page.waitForResponse(response => response.url().endsWith(`/${active.incident_ids[0]}/resolve`));
  await dialog.getByRole('button', { name: 'Подтвердить', exact: true }).click();
  expect((await resolved).ok()).toBe(true);
  await page.keyboard.press('Escape');
  await expect(dialog).toBeHidden();
  await expect.poll(async () => (await mapHouses(page.request, mapPath)).get(house.id)?.report_count).toBe(0);
  await expect.poll(() => heatPixels(canvas)).toEqual(baseline);

  await queueService(page, 'Отопление');
  await expect(map.getByText(heating.label, { exact: true })).toBeVisible();
  await expect(map.getByText(house.label, { exact: true })).toHaveCount(0);
  await page.getByRole('button', { name: 'Скрыть карту', exact: true }).click();
  await expect(canvas).toHaveCount(0);
});

import { test, expect } from '@playwright/test';
import { randomUUID } from 'node:crypto';
import { signInDispatcher } from './heatmap-fixtures.mjs';
import { write } from './live-fixtures.mjs';
import { registerAccount, submitReport } from './acceptance-fixtures.mjs';

test('dispatcher claims, changes and resets priority, and closes a real three-resident incident', async ({ page, browser, baseURL }) => {
  await signInDispatcher(page.request);
  const catalog = await page.request.get('/api/v1/dispatch/catalog').then(response => response.json());
  const district = catalog.districts[0];
  const house = await write(page.request, '/api/v1/dispatch/buildings', {
    district_id: district.id, city: district.city, street: 'Приёмка инцидента ' + randomUUID().slice(0, 8),
    number: '31', longitude: 50.143, latitude: 53.193, services: ['POWER'],
  });
  const residents = [];
  try {
    for (let index = 0; index < 3; index++) {
      const resident = await browser.newContext({ baseURL });
      residents.push(resident);
      const account = await registerAccount(resident.request, { building_id: house.id });
      await submitReport(resident.request, account);
    }
    let incident;
    await expect.poll(async () => {
      const listing = await page.request.get('/api/v1/dispatch/incidents?state=OPEN&service=POWER').then(response => response.json());
      incident = listing.results.find(row => row.building_id === house.id);
      return incident?.vote_count;
    }, { timeout: 10000 }).toBe(3);
    await page.goto('/dispatch');
    await page.getByRole('button', { name: house.label, exact: true }).click();
    const dialog = page.getByRole('dialog');
    await dialog.getByRole('button', { name: 'Взять в работу', exact: true }).click();
    await expect(dialog.getByRole('button', { name: 'Взять в работу', exact: true })).toHaveCount(0);
    const detail = () => page.request.get('/api/v1/dispatch/incidents/' + incident.id).then(response => response.json());
    expect((await detail()).state).toBe('INVESTIGATING');
    for (const [label, expected] of [['P1', 'P1'], ['Автоматический', 'P3']]) {
      await dialog.getByRole('button', { name: 'Изменить приоритет', exact: true }).click();
      await dialog.getByRole('combobox', { name: 'Ручной приоритет', exact: true }).click();
      await page.getByRole('option', { name: label, exact: true }).click();
      await dialog.getByLabel('Причина', { exact: true }).fill('Решение проверено диспетчером');
      await dialog.getByRole('button', { name: 'Подтвердить', exact: true }).click();
      await expect(dialog.locator('.pill.warning').first()).toHaveText(expected);
      expect((await detail()).manual_priority).toBe(label === 'P1' ? 'P1' : null);
    }
    await dialog.getByRole('button', { name: 'Закрыть инцидент', exact: true }).click();
    await dialog.getByLabel('Причина', { exact: true }).fill('Проверка завершена без утверждения о восстановлении');
    await dialog.getByRole('button', { name: 'Подтвердить', exact: true }).click();
    await expect.poll(async () => (await detail()).state).toBe('RESOLVED');
    for (const resident of residents) {
      const history = await resident.request.get('/api/v1/resident/reports').then(response => response.json());
      expect(history.results[0].state).toBe('INCIDENT_RESOLVED');
    }
    const newcomer = await browser.newContext({ baseURL });
    residents.push(newcomer);
    const account = await registerAccount(newcomer.request, { building_id: house.id });
    await submitReport(newcomer.request, account);
    await expect.poll(async () => {
      const history = await newcomer.request.get('/api/v1/resident/reports').then(response => response.json());
      return history.results[0]?.state;
    }).toBe('WAITING_CLUSTER');
    const open = await page.request.get('/api/v1/dispatch/incidents?state=OPEN&service=POWER').then(response => response.json());
    expect(open.results.filter(row => row.building_id === house.id)).toHaveLength(0);
  } finally { for (const resident of residents) await resident.close(); }
});

test('a resident submits every connected service through the UI', async ({ page }) => {
  const cases = [
    ['HEATING', 'Отопление', 'Нет отопления в доме.'],
    ['HOT_WATER', 'Горячая вода', 'Нет горячей воды в доме.'],
    ['POWER', 'Электроэнергия', 'Нет электричества в доме.'],
    ['COLD_WATER', 'Холодная вода', 'Нет холодной воды в доме.'],
    ['WASTEWATER', 'Водоотведение', 'Не работает канализация в доме.'],
  ];
  await registerAccount(page.request, { services: cases.map(([service]) => service) });
  for (const [service, label, description] of cases) {
    await page.goto('/');
    await page.getByRole('combobox', { name: 'Услуга', exact: true }).click();
    await page.getByRole('option', { name: label, exact: true }).click();
    await page.getByLabel('Что случилось?').fill(description);
    const posted = page.waitForResponse(response => response.url().endsWith('/api/v1/public/reports') && response.request().method() === 'POST');
    await page.getByRole('button', { name: 'Отправить сообщение', exact: true }).click();
    const response = await posted;
    expect(response.status()).toBe(201);
    expect((await response.json()).service).toBe(service);
    await expect(page).toHaveURL(/\/report\/[^/]+$/);
  }
  const history = await page.request.get('/api/v1/resident/reports').then(response => response.json());
  expect(new Set(history.results.map(report => report.service))).toEqual(new Set(cases.map(([service]) => service)));
});

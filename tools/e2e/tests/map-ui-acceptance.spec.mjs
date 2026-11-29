import { test, expect } from '@playwright/test';
import { randomUUID } from 'node:crypto';
import { signInDispatcher } from './heatmap-fixtures.mjs';
import { write } from './live-fixtures.mjs';
import { assertReflow, registerAccount, submitReport } from './acceptance-fixtures.mjs';

test('map controls remain reachable after narrow resize with doubled text', async ({ page }) => {
  await page.route('https://api-maps.yandex.ru/**', route => route.abort());
  await signInDispatcher(page.request);
  await page.goto('/dispatch');
  await page.getByRole('button', { name: 'Карта', exact: true }).click();
  await page.evaluate(() => document.documentElement.style.fontSize = '200%');
  const map = page.locator('.map-panel');
  for (const width of [320, 390, 768, 1440, 320]) {
    await page.setViewportSize({ width, height: 844 });
    await assertReflow(page);
    for (const name of ['Приблизить карту', 'Отдалить карту', 'Весь город']) {
      const control = map.getByRole('button', { name, exact: true });
      const geometry = await control.evaluate(button => {
        const box = button.getBoundingClientRect();
        const frame = button.closest('.map-frame').getBoundingClientRect();
        return { left: box.left, right: box.right, top: box.top, bottom: box.bottom,
          frame: { left: frame.left, right: frame.right, top: frame.top, bottom: frame.bottom } };
      });
      expect(geometry.left).toBeGreaterThanOrEqual(geometry.frame.left - 1);
      expect(geometry.right).toBeLessThanOrEqual(geometry.frame.right + 1);
      expect(geometry.top).toBeGreaterThanOrEqual(geometry.frame.top - 1);
      expect(geometry.bottom).toBeLessThanOrEqual(geometry.frame.bottom + 1);
      await control.click({ trial: true });
    }
  }
});

test('expanded map addresses wrap at narrow widths with doubled text', async ({ page }) => {
  await page.route('https://api-maps.yandex.ru/**', route => route.abort());
  await signInDispatcher(page.request);
  const catalog = await page.request.get('/api/v1/dispatch/catalog').then(response => response.json());
  const district = catalog.districts[0];
  const house = await write(page.request, '/api/v1/dispatch/buildings', {
    district_id: district.id, city: district.city, street: 'Карта' + 'Я'.repeat(95) + randomUUID().slice(0, 8),
    number: '29', longitude: 50.145, latitude: 53.194, services: ['HEATING'],
  });
  await page.goto('/dispatch');
  await page.getByRole('button', { name: 'Карта', exact: true }).click();
  const map = page.locator('.map-panel');
  await map.locator('summary').click();
  await expect(map.getByText(house.label, { exact: true })).toBeVisible();
  await page.evaluate(() => document.documentElement.style.fontSize = '200%');
  for (const width of [320, 390, 768, 1440, 320]) {
    await page.setViewportSize({ width, height: 844 });
    await assertReflow(page);
    const list = await map.locator('.map-items').evaluate(element => ({
      content: element.scrollWidth, inner: element.clientWidth,
    }));
    expect(list.content).toBeLessThanOrEqual(list.inner + 1);
    const address = await map.getByText(house.label, { exact: true }).evaluate(element => ({
      content: element.scrollWidth, inner: element.clientWidth,
    }));
    expect(address.content).toBeLessThanOrEqual(address.inner + 1);
  }
});

test('the same map opens fullscreen and stays open behind its selected card', async ({ page, browser, baseURL }) => {
  await page.setViewportSize({ width: 390, height: 740 });
  await page.route('https://api-maps.yandex.ru/**', route => route.abort());
  await signInDispatcher(page.request);
  const houses = await page.request.get('/api/v1/public/addresses?q=Солнечная').then(response => response.json());
  const house = houses[0];
  const resident = await browser.newContext({ baseURL });
  try {
    const account = await registerAccount(resident.request, { building_id: house.id, services: ['HEATING'] });
    await submitReport(resident.request, account, 'Батареи холодные. Проверка полноэкранной карты.');
  } finally { await resident.close(); }

  await page.goto('/dispatch');
  await page.getByRole('button', { name: 'Сигналы', exact: true }).click();
  await page.getByRole('button', { name: 'Карта', exact: true }).click();
  const map = page.getByRole('region', { name: 'Тепловая карта обращений' });
  const canvas = await map.locator('canvas').elementHandle();
  const inlineHeight = (await map.locator('.map-frame').boundingBox()).height;
  const expand = map.getByRole('button', { name: 'Развернуть карту на весь экран' });
  await expand.click();
  const fullscreen = page.getByRole('dialog', { name: 'Тепловая карта обращений' });
  await expect(fullscreen).toBeVisible();
  expect(await fullscreen.boundingBox()).toMatchObject({ x: 0, y: 0, width: 390, height: 740 });
  expect(await canvas.evaluate(node => node.closest('dialog')?.matches(':modal'))).toBe(true);
  expect((await fullscreen.locator('.map-frame').boundingBox()).height).toBeGreaterThan(inlineHeight);
  await page.setViewportSize({ width: 320, height: 740 });
  await page.evaluate(() => document.documentElement.style.fontSize = '200%');
  await assertReflow(page);
  await fullscreen.getByRole('button', { name: 'Весь город', exact: true }).click();
  await fullscreen.locator('summary').click();
  await fullscreen.getByRole('button', { name: house.label, exact: true }).click();

  const card = page.getByRole('dialog', { name: 'Карточка', exact: true });
  await expect(card).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(card).toBeHidden();
  await expect(fullscreen).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(fullscreen).toBeHidden();
  await expect(expand).toBeFocused();
  await expect.poll(() => canvas.evaluate(node => node.isConnected && !node.closest('dialog'))).toBe(true);

  await expand.click();
  await fullscreen.getByRole('button', { name: 'Закрыть полноэкранную карту' }).click();
  await expect(expand).toBeFocused();
});

import { test, expect } from '@playwright/test';
import { randomUUID } from 'node:crypto';
import { signInDispatcher } from './heatmap-fixtures.mjs';
import { write } from './live-fixtures.mjs';
import { assertReflow } from './acceptance-fixtures.mjs';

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

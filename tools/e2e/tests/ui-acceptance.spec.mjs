import { test, expect } from '@playwright/test';
import { randomUUID } from 'node:crypto';
import { signInDispatcher } from './heatmap-fixtures.mjs';
import { write } from './live-fixtures.mjs';
import { registerAccount, assertReflow } from './acceptance-fixtures.mjs';

test.use({ locale: 'ru-RU', timezoneId: 'Europe/Samara' });

async function repairForm(page) {
  await signInDispatcher(page.request);
  await page.goto('/dispatch');
  await page.getByRole('button', { name: 'Ремонты', exact: true }).click();
  await page.getByRole('button', { name: 'Новый ремонт', exact: true }).click();
  const dialog = page.getByRole('dialog');
  await dialog.getByLabel('Источник сведений', { exact: true }).fill('Пользовательская приёмка');
  await dialog.getByLabel('Публичное описание', { exact: true }).fill('Проверка клавиатуры и размера формы');
  const input = dialog.getByRole('combobox', { name: 'Добавить дом', exact: true });
  await input.fill('Солнечная');
  await page.getByRole('option').first().click();
  return { dialog, input };
}

test('login and expanded dispatcher fit 320 CSS pixels with doubled text', async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 740 });
  await page.goto('/login');
  await page.evaluate(() => document.documentElement.style.fontSize = '200%');
  await assertReflow(page);
  await signInDispatcher(page.request);
  await page.goto('/dispatch');
  await page.getByRole('navigation', { name: 'Очереди диспетчера' }).waitFor();
  await page.evaluate(() => document.documentElement.style.fontSize = '200%');
  await page.locator('.filter-panel summary').click();
  await assertReflow(page);
  for (const font of ['Arial', 'Verdana']) {
    await page.evaluate(font => document.documentElement.style.fontFamily = font, font);
    await assertReflow(page);
  }
});

test('address Escape closes suggestions before the repair dialog and restores focus', async ({ page }) => {
  const { dialog, input } = await repairForm(page);
  await input.fill('Солнечная');
  await page.getByRole('option').first().waitFor();
  await input.press('Escape');
  await expect(dialog).toBeVisible();
  await expect(page.getByRole('option')).toHaveCount(0);
  await expect(dialog.getByLabel('Публичное описание')).toHaveValue('Проверка клавиатуры и размера формы');
  await page.keyboard.press('Escape');
  await expect(dialog).not.toBeVisible();
  await expect(page.getByRole('button', { name: 'Новый ремонт', exact: true })).toBeFocused();
});

test('a scrollable repair drawer locks the background until it closes', async ({ page }) => {
  await page.setViewportSize({ width: 1120, height: 340 });
  await signInDispatcher(page.request);
  await page.goto('/dispatch');
  await page.getByRole('button', { name: 'Ремонты', exact: true }).click();
  await page.getByRole('button', { name: 'Новый ремонт', exact: true }).click();
  const dialog = page.getByRole('dialog');
  const description = dialog.getByLabel('Публичное описание');
  await expect(description).not.toBeInViewport();
  const position = await page.evaluate(() => window.scrollY);
  const direction = position > 0 ? -1 : 1;
  await page.mouse.move(35, 305);
  await page.mouse.wheel(0, direction * 600);
  await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
  expect(await page.evaluate(() => window.scrollY)).toBe(position);

  await page.mouse.move(850, 290);
  await page.mouse.wheel(0, 650);
  await expect(description).toBeInViewport();
  expect(await page.evaluate(() => window.scrollY)).toBe(position);

  await page.keyboard.press('Escape');
  await expect(dialog).toBeHidden();
  await expect(page.getByRole('button', { name: 'Новый ремонт', exact: true })).toBeFocused();
  await page.mouse.move(35, 305);
  await page.mouse.wheel(0, direction * 600);
  await expect.poll(() => page.evaluate(() => window.scrollY)).not.toBe(position);
});

test('Enter without an active address does not submit a valid repair form', async ({ page }) => {
  const { dialog, input } = await repairForm(page);
  await dialog.getByRole('combobox', { name: 'Услуга', exact: true }).click();
  await dialog.getByRole('option', { name: 'Отопление', exact: true }).click();
  await expect(dialog.getByRole('button', { name: 'Создать черновик' })).toBeEnabled();
  await input.fill('Солнечная');
  await page.getByRole('option').first().waitFor();
  await dialog.locator('form').evaluate(form => {
    window.__unexpectedRepairSubmits = 0;
    form.addEventListener('submit', () => window.__unexpectedRepairSubmits++);
  });
  await input.press('Enter');
  expect(await page.evaluate(() => window.__unexpectedRepairSubmits)).toBe(0);
  await expect(dialog).toBeVisible();
  await input.press('ArrowDown');
  await input.press('Enter');
  await expect(dialog.locator('.address-list li')).toHaveCount(1);
});

test('long saved addresses and open suggestions fit during live repair resize', async ({ page }) => {
  await signInDispatcher(page.request);
  const catalog = await page.request.get('/api/v1/dispatch/catalog').then(response => response.json());
  const street = 'Длинная' + 'Я'.repeat(95) + randomUUID().slice(0, 8);
  const district = catalog.districts[0];
  const house = await write(page.request, '/api/v1/dispatch/buildings', {
    district_id: district.id, city: district.city, street, number: '17',
    longitude: 50.145, latitude: 53.194, services: ['HEATING'],
  });
  const repair = await write(page.request, '/api/v1/dispatch/repairs', {
    service: 'HEATING', type: 'PLANNED', building_ids: [house.id],
    description: 'Ресайз ремонта ' + randomUUID(), source: 'Пользовательская приёмка',
  });
  await page.goto('/dispatch');
  await page.getByRole('button', { name: 'Ремонты', exact: true }).click();
  await page.getByRole('button', { name: repair.description, exact: true }).click();
  const dialog = page.getByRole('dialog');
  await dialog.getByRole('button', { name: /Изменить данные/ }).click();
  await dialog.getByLabel('Публичное описание').fill('Черновик не теряется при ресайзе');
  const input = dialog.getByRole('combobox', { name: 'Добавить дом', exact: true });
  await input.fill(street.slice(-8));
  await page.getByRole('option', { name: house.label }).waitFor();
  for (const width of [320, 360, 390, 768, 1024, 1440, 1920, 390]) {
    await page.setViewportSize({ width, height: 844 });
    await assertReflow(page);
    await expect(dialog.getByLabel('Публичное описание')).toHaveValue('Черновик не теряется при ресайзе');
    const option = page.getByRole('option', { name: house.label });
    expect(await option.evaluate(element => element.scrollWidth <= element.clientWidth + 1)).toBe(true);
  }
});

test('report character boundaries count Unicode characters and preserve the valid maximum', async ({ page }) => {
  await registerAccount(page.request);
  await page.goto('/');
  const text = page.getByLabel('Что случилось?');
  const submit = page.getByRole('button', { name: 'Отправить сообщение', exact: true });
  for (const value of ['   ', 'АБ', '🙂'.repeat(501)]) {
    await text.fill(value);
    await expect(submit).toBeDisabled();
  }
  await text.fill('АБВ');
  await expect(submit).toBeEnabled();
  await text.fill('🙂'.repeat(500));
  await expect(submit).toBeEnabled();
  const posted = page.waitForResponse(response => response.url().endsWith('/api/v1/public/reports') && response.request().method() === 'POST');
  await submit.click();
  expect((await posted).status()).toBe(201);
  await expect(page).toHaveURL(/\/report\/[^/]+$/);
});

import { test, expect } from '@playwright/test';
import { randomUUID } from 'node:crypto';
import { changeRepair, endActiveRepair, liveActors, makeRepair, write } from './live-fixtures.mjs';

test('another dispatcher updates the queue, open card, dirty form and catalog through real WebSocket frames', async ({ browser, baseURL }) => {
  const app = await liveActors(browser, baseURL);
  let repair;
  try {
    const { page, writer, messages } = app;
    const started = Date.now();
    repair = await makeRepair(writer.request);
    const row = page.getByRole('button', { name: repair.description, exact: true });
    await expect(row).toBeVisible({ timeout: 3000 });
    expect(messages.some(event => event.entity_type === 'repair' && event.entity_id === repair.id)).toBe(true);
    console.log(`peer repair visible in ${Date.now() - started} ms`);
    await row.click();
    const dialog = page.getByRole('dialog');
    const updated = 'Изменено другой сессией ' + randomUUID();
    repair = await changeRepair(writer.request, repair, { status: 'ACTIVE', description: updated });
    await expect(dialog.getByRole('heading', { name: updated, exact: true })).toBeVisible({ timeout: 3000 });
    await dialog.getByRole('button', { name: /Изменить данные/ }).click();
    const input = dialog.getByLabel('Публичное описание');
    await input.fill('Мои несохранённые данные');
    repair = await changeRepair(writer.request, repair, { description: updated + ' новая версия' });
    await expect(dialog.getByRole('button', { name: 'Сохранить изменения', exact: true })).toBeDisabled({ timeout: 3000 });
    await expect(input).toHaveValue('Мои несохранённые данные');
    await dialog.getByRole('button', { name: 'Отмена', exact: true }).click();
    await expect(dialog.getByRole('heading', { name: repair.description, exact: true })).toBeVisible();
    await page.keyboard.press('Escape');

    const catalog = await writer.request.get('/api/v1/dispatch/catalog').then(response => response.json());
    const district = catalog.districts.find(item => item.name === 'Северный');
    const longitude = catalog.bbox[2] + 0.01;
    const catalogChanged = page.waitForResponse(response => response.url().endsWith('/dispatch/catalog'), { timeout: 3000 });
    await write(writer.request, '/api/v1/dispatch/buildings', {
      city: district.city, district_id: district.id, street: 'Live адрес ' + randomUUID().slice(0, 8),
      number: '1', longitude, latitude: 53.195, services: ['POWER'],
    });
    expect((await catalogChanged).ok()).toBe(true);
    const refreshed = await (await catalogChanged).json();
    expect(refreshed.bbox[2]).toBeGreaterThanOrEqual(longitude);
    expect(messages.some(event => event.entity_type === 'catalog')).toBe(true);
  } finally {
    await endActiveRepair(app.writer.request, repair?.id);
    await app.close();
  }
});

test('a real pong keeps the channel alive and reconnect catches a peer update missed while offline', async ({ browser, baseURL }) => {
  const app = await liveActors(browser, baseURL);
  try {
    const { page, reader, writer, messages } = app;
    const repair = await makeRepair(writer.request);
    await expect(page.getByRole('button', { name: repair.description, exact: true })).toBeVisible({ timeout: 3000 });
    await page.evaluate(() => window.__liveSockets.find(socket => socket.readyState === WebSocket.OPEN).send(JSON.stringify({ type: 'ping' })));
    await expect.poll(() => messages.some(event => event.type === 'pong'), { timeout: 3000 }).toBe(true);
    await reader.setOffline(true);
    await page.evaluate(() => window.__liveSockets.forEach(socket => socket.close()));
    const description = 'Пропущено при разрыве ' + randomUUID();
    await changeRepair(writer.request, repair, { description });
    await reader.setOffline(false);
    await expect(page.locator('.connection.online')).toBeVisible({ timeout: 5000 });
    await expect(page.getByRole('button', { name: description, exact: true })).toBeVisible({ timeout: 3000 });
    expect(await page.evaluate(() => window.__liveSockets.length)).toBeGreaterThan(1);
  } finally {
    await app.close();
  }
});

test('malformed and binary WebSocket frames close safely and the UI reconnects', async ({ browser, baseURL }) => {
  const app = await liveActors(browser, baseURL);
  try {
    for (const [kind, code] of [['text', 1007], ['binary', 1003]]) {
      await expect(app.page.locator('.connection.online')).toBeVisible({ timeout: 5000 });
      await app.page.evaluate(kind => {
        window.__auditSocketClose = null;
        const socket = window.__liveSockets.findLast(candidate => candidate.readyState === WebSocket.OPEN);
        socket.addEventListener('close', event => window.__auditSocketClose = event.code);
        socket.send(kind === 'text' ? '{' : new Uint8Array([1, 2, 3]));
      }, kind);
      await expect.poll(() => app.page.evaluate(() => window.__auditSocketClose)).toBe(code);
      await expect.poll(() => app.page.evaluate(() => window.__liveSockets.filter(socket => socket.readyState === WebSocket.OPEN).length), { timeout: 5000 }).toBe(1);
    }
  } finally { await app.close(); }
});

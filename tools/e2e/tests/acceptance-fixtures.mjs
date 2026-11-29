import { expect } from '@playwright/test';
import { randomUUID } from 'node:crypto';

export const consentVersion = 'demo-2026-11-28';

export async function csrfHeaders(request) {
  const response = await request.get('/api/v1/public/session');
  expect(response.ok()).toBeTruthy();
  return { 'X-CSRFToken': (await response.json()).csrf_token };
}

export async function registerAccount(request, values = {}) {
  const addresses = await request.get('/api/v1/public/addresses?q=' + encodeURIComponent('Солнечная'))
    .then(response => response.json());
  const username = 'acceptance_' + randomUUID().slice(0, 10);
  const password = 'HeatUi!29Safe' + randomUUID().slice(0, 8);
  const body = { username, password, full_name: 'Проверочный Житель', email: username + '@example.test',
    building_id: addresses[0].id, services: ['POWER'], consent_version: consentVersion, ...values };
  const response = await request.post('/api/v1/resident/register', {
    headers: await csrfHeaders(request), data: body,
  });
  expect(response.status()).toBe(201);
  return { ...await response.json(), username, password, building_id: body.building_id, service: body.services[0] };
}

export async function submitReport(request, account, description = 'Нет электричества. Проверка приёмки.') {
  const response = await request.post('/api/v1/public/reports', {
    headers: { ...await csrfHeaders(request), 'Idempotency-Key': randomUUID() },
    data: { building_id: account.building_id, service: account.service || 'POWER', description },
  });
  expect(response.status()).toBe(201);
  return response.json();
}

export async function assertReflow(page) {
  const size = await page.evaluate(() => ({ viewport: innerWidth, document: document.documentElement.scrollWidth }));
  expect(size.document).toBeLessThanOrEqual(size.viewport + 1);
  for (const filter of await page.locator('.filters:visible').all()) {
    const dimensions = await filter.evaluate(element => ({ content: element.scrollWidth, inner: element.clientWidth }));
    expect(dimensions.content).toBeLessThanOrEqual(dimensions.inner + 1);
  }
  const dialogs = page.locator('dialog[open]');
  if (await dialogs.count()) {
    const dimensions = await dialogs.evaluate(dialog => ({
      left: dialog.getBoundingClientRect().left, right: dialog.getBoundingClientRect().right,
      inner: dialog.clientWidth, content: dialog.scrollWidth, viewport: innerWidth,
    }));
    expect(dimensions.left).toBeGreaterThanOrEqual(-1);
    expect(dimensions.right).toBeLessThanOrEqual(dimensions.viewport + 1);
    expect(dimensions.content).toBeLessThanOrEqual(dimensions.inner + 1);
  }
}

import { test, expect } from '@playwright/test';
import { registerAccount, submitReport, csrfHeaders } from './acceptance-fixtures.mjs';
import { randomUUID } from 'node:crypto';

test('peer status and employee APIs stay private and CSRF failures do not create reports', async ({ browser, baseURL }) => {
  const owner = await browser.newContext({ baseURL });
  const peer = await browser.newContext({ baseURL });
  try {
    const account = await registerAccount(owner.request);
    const other = await registerAccount(peer.request);
    const report = await submitReport(owner.request, account);
    const path = '/api/v1/public/reports/' + report.status_url.split('/').pop() + '/status';
    const ownStatus = await owner.request.get(path);
    expect(ownStatus.status()).toBe(200);
    expect(ownStatus.headers()['cache-control']).toContain('no-store');
    const policies = ownStatus.headers()['referrer-policy'].split(',').map(value => value.trim());
    expect(policies.length).toBeGreaterThan(0);
    expect(policies.every(value => value === 'no-referrer')).toBe(true);
    const session = (await owner.cookies()).find(cookie => cookie.name === 'sessionid');
    expect(session.httpOnly).toBe(true);
    expect(session.sameSite).toBe('Lax');
    expect((await peer.request.get(path)).status()).toBe(404);
    for (const path of ['/api/v1/dispatch/incidents', '/api/v1/dispatch/reports', '/api/v1/dispatch/repairs', '/api/v1/dispatch/catalog', '/api/v1/dispatch/map']) {
      expect((await peer.request.get(path)).status()).toBe(403);
    }
    const before = await owner.request.get('/api/v1/resident/reports').then(response => response.json());
    const body = { building_id: account.building_id, service: 'POWER', description: 'Нет электричества.' };
    expect((await owner.request.post('/api/v1/public/reports', { data: body })).status()).toBe(403);
    expect((await owner.request.post('/api/v1/public/reports', {
      headers: { ...await csrfHeaders(owner.request), Origin: 'https://untrusted.invalid' }, data: body,
    })).status()).toBe(403);
    const after = await owner.request.get('/api/v1/resident/reports').then(response => response.json());
    expect(after.count).toBe(before.count);
    const roleAttempt = await peer.request.post('/api/v1/session/login', {
      headers: await csrfHeaders(peer.request), data: { username: other.username, password: other.password },
    });
    expect(roleAttempt.status()).toBe(403);
  } finally { await owner.close(); await peer.close(); }
});

test('expired resident cookies clear visible profile and history when the user refreshes', async ({ page, context }) => {
  const account = await registerAccount(page.request);
  await submitReport(page.request, account);
  await page.goto('/account');
  await expect(page.locator('[data-account-number]')).toBeVisible();
  await expect(page.getByRole('link', { name: 'Открыть обращение' }).first()).toBeVisible();
  await context.clearCookies();
  await page.getByRole('button', { name: 'Обновить историю', exact: true }).click();
  await expect(page).toHaveURL(/\/login(?:\?|$)/);
  await expect(page.locator('[data-account-number]')).toHaveCount(0);
  await expect(page.locator('.account-report-list')).toHaveCount(0);
});

test('stored markup stays text and browser back after logout cannot restore the account', async ({ page }) => {
  const marker = '<img data-audit-xss src=x onerror="window.__auditXss=1">';
  const account = await registerAccount(page.request, { full_name: marker });
  await submitReport(page.request, account, 'Нет электричества. ' + marker);
  await page.goto('/account');
  await expect(page.locator('.account-heading')).toContainText(marker);
  await expect(page.locator('.account-report-list')).toContainText(marker);
  await expect(page.locator('img[data-audit-xss]')).toHaveCount(0);
  expect(await page.evaluate(() => window.__auditXss === 1)).toBe(false);
  await page.getByRole('button', { name: 'Выйти из кабинета', exact: true }).click();
  await expect(page).toHaveURL(/\/login/);
  await page.goBack();
  await expect(page.locator('[data-account-number]')).toHaveCount(0);
  expect((await page.request.get('/api/v1/resident/profile')).status()).toBe(401);
});

test('offline submission keeps the draft and recovery creates exactly one report', async ({ page, context }) => {
  await registerAccount(page.request);
  await page.goto('/');
  const text = 'Нет электричества. Не потерять черновик после отсутствия сети.';
  const input = page.getByLabel('Что случилось?');
  await input.fill(text);
  await context.setOffline(true);
  await page.getByRole('button', { name: 'Отправить сообщение', exact: true }).click();
  await expect(page.getByRole('alert')).toBeVisible();
  await expect(input).toHaveValue(text);
  await context.setOffline(false);
  await page.getByRole('button', { name: 'Отправить сообщение', exact: true }).click();
  await expect(page).toHaveURL(/\/report\/[^/]+$/);
  const history = await page.request.get('/api/v1/resident/reports').then(response => response.json());
  expect(history.count).toBe(1);
  expect(history.results[0].description).toBe(text);
});

test('admin login keeps CSRF and shares the API brute-force budget', async ({ request }) => {
  const body = { username: 'admin_audit_' + randomUUID().slice(0, 10), password: 'Incorrect!29OwnedAudit' };
  const headers = await csrfHeaders(request);
  expect((await request.post('/admin/login/', { form: body })).status()).toBe(403);
  for (let attempt = 0; attempt < 5; attempt++) {
    expect((await request.post('/admin/login/', { form: body, headers })).status()).toBe(200);
  }
  const limited = await request.post('/api/v1/session/login', { data: body, headers });
  expect(limited.status()).toBe(429);
  expect(Number(limited.headers()['retry-after'])).toBeGreaterThan(0);
});

test('a report POST after session expiry redirects to login without retaining the protected page', async ({ page, context }) => {
  await registerAccount(page.request);
  await page.goto('/');
  await page.getByLabel('Что случилось?').fill('Нет электричества. Сеанс истёк перед отправкой.');
  await context.clearCookies();
  await page.getByRole('button', { name: 'Отправить сообщение', exact: true }).click();
  await expect(page).toHaveURL(/\/login(?:\?|$)/);
  await expect(page.locator('.report-form')).toHaveCount(0);
});

test('malformed JSON, unsupported charset and oversized direct requests fail safely', async ({ request, baseURL }) => {
  const account = await registerAccount(request);
  const headers = { ...await csrfHeaders(request), 'Content-Type': 'application/json', 'Idempotency-Key': randomUUID() };
  const nested = await request.post('/api/v1/public/reports', { headers, data: '['.repeat(1500) + '0' + ']'.repeat(1500) });
  expect(nested.status()).toBe(400);
  expect((await nested.json()).code).toBe('PARSE_ERROR');
  const codec = await request.post('/api/v1/public/reports', {
    headers: { ...headers, 'Content-Type': 'application/json; charset=unicode_escape' }, data: '{}',
  });
  expect(codec.status()).toBe(400);
  const direct = new URL(baseURL);
  direct.port = process.env.BACKEND_PORT || '8000';
  const large = await request.post(new URL('/api/v1/public/reports', direct).href, {
    headers, data: JSON.stringify({ description: 'x'.repeat(65536) }),
  });
  expect(large.status()).toBe(413);
  expect((await large.json()).code).toBe('REQUEST_TOO_LARGE');
  const accepted = await request.post('/api/v1/public/reports', {
    headers, data: { building_id: account.building_id, service: 'POWER', description: 'Нет электричества.' },
  });
  expect(accepted.status()).toBe(201);
  const history = await request.get('/api/v1/resident/reports').then(response => response.json());
  expect(history.count).toBe(1);
});

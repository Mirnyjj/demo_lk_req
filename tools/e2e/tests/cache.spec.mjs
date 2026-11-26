import { test, expect } from '@playwright/test';

test('hashed assets are cached while HTML and API responses stay private', async ({ request }) => {
  const page = await request.get('/');
  expect(page.ok()).toBeTruthy();
  expect(page.headers()['cache-control']).toContain('no-store');
  const assets = [...new Set([...((await page.text()).matchAll(/["'](\/assets\/[^"']+)["']/g))]
    .map((match) => match[1]))];
  expect(assets.length).toBeGreaterThan(0);
  for (const path of assets) {
    const response = await request.get(path);
    expect(response.ok()).toBeTruthy();
    expect(response.headers()['cache-control']).toContain('max-age=31536000');
    expect(response.headers()['cache-control']).toContain('immutable');
    expect(response.headers()['x-frame-options']).toBe('DENY');
    expect(response.headers()['x-content-type-options']).toBe('nosniff');
    expect(response.headers()['referrer-policy']).toBe('no-referrer');
  }
  for (const path of ['/report/cache-check', '/api/v1/public/session']) {
    const response = await request.get(path);
    expect(response.ok()).toBeTruthy();
    expect(response.headers()['cache-control']).toContain('no-store');
  }
  const missing = await request.get('/assets/absent.js');
  expect(missing.status()).toBe(404);
  expect(missing.headers()['cache-control'] || '').not.toContain('immutable');
});

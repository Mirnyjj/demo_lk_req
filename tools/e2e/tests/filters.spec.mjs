import { existsSync } from 'node:fs';
import { test, expect } from '@playwright/test';

const envFile = new URL('../../../.env', import.meta.url);
if (existsSync(envFile)) process.loadEnvFile(envFile);

async function signIn(request) {
  const username = process.env.DEMO_DISPATCHER1_USERNAME;
  const password = process.env.DEMO_DISPATCHER1_PASSWORD;
  if (!username || !password) throw new Error('Set the demo dispatcher credentials.');
  const session = await request.get('/api/v1/public/session');
  expect(session.ok()).toBe(true);
  const { csrf_token } = await session.json();
  const login = await request.post('/api/v1/session/login', {
    data: { username, password },
    headers: { 'X-CSRFToken': csrf_token },
  });
  expect(login.ok()).toBe(true);
}

test('the repair queue stays in place while status results are loading', async ({ page }) => {
  await signIn(page.request);
  await page.setViewportSize({ width: 390, height: 560 });
  await page.goto('/dispatch');
  await page.getByRole('button', { name: 'Ремонты', exact: true }).click();
  const queue = page.getByRole('region', { name: 'Таблица очереди' });
  await expect(queue.getByRole('button').first()).toBeVisible();
  await page.getByText('Фильтры очереди', { exact: false }).first().click();
  const status = page.getByRole('combobox', { name: 'Статус', exact: true });
  await status.focus();
  const before = await queue.boundingBox();
  const scrollBefore = await page.evaluate(() => scrollY);
  const list = page.getByRole('listbox');
  await status.press('Enter');
  await expect(list).toBeVisible();
  const opened = await page.getByRole('region', { name: 'Таблица очереди', includeHidden: true }).boundingBox();
  expect(Math.abs(opened.width - before.width)).toBeLessThanOrEqual(1);
  await page.keyboard.press('Escape');
  await expect(list).toBeHidden();
  await expect(status).toBeFocused();

  const requestStarted = Promise.withResolvers();
  const release = Promise.withResolvers();
  const isFiltered = url => url.pathname.endsWith('/dispatch/repairs') && url.searchParams.get('state') === 'ACTIVE';
  await page.route(isFiltered, async route => {
    requestStarted.resolve();
    await release.promise;
    await route.continue();
  });
  let filteredResponse;
  try {
    await status.press('Enter');
    await expect(list.getByRole('option', { name: 'Все статусы', exact: true })).toBeFocused();
    for (const name of ['Черновик', 'Запланирован', 'Активен']) {
      await page.keyboard.press('ArrowDown');
      await expect(list.getByRole('option', { name, exact: true })).toBeFocused();
    }
    await page.keyboard.press('Enter');
    await requestStarted.promise;
    await expect(queue).toBeVisible({ timeout: 1500 });
    const during = await queue.boundingBox();
    expect(Math.abs(during.height - before.height)).toBeLessThanOrEqual(1);
    expect(Math.abs(await page.evaluate(() => scrollY) - scrollBefore)).toBeLessThanOrEqual(1);
    filteredResponse = page.waitForResponse(response => isFiltered(new URL(response.url())));
  } finally {
    release.resolve();
  }
  const { results } = await (await filteredResponse).json();
  await expect(queue.getByRole('button')).toHaveCount(results.length);
  await expect(queue.getByText('Активен', { exact: true }).first()).toBeVisible();
});

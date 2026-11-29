import { test, expect } from '@playwright/test';
import { registerAccount, submitReport } from './acceptance-fixtures.mjs';
import { signInDispatcher } from './heatmap-fixtures.mjs';

test('dispatcher paginates real reports without losing service filters or duplicating rows', async ({ page, browser, baseURL }) => {
  const actors = [];
  try {
    for (let actor = 0; actor < 3; actor++) {
      const context = await browser.newContext({ baseURL });
      actors.push(context);
      const account = await registerAccount(context.request, { services: ['WASTEWATER'] });
      for (let report = 0; report < 9; report++) {
        await submitReport(context.request, account, 'Не работает канализация. Проверка страниц.');
      }
    }
    await expect.poll(async () => {
      const histories = await Promise.all(actors.map(context => context.request.get('/api/v1/resident/reports').then(response => response.json())));
      return histories.every(history => history.results.every(report => report.state !== 'RECEIVED'));
    }, { timeout: 10000 }).toBe(true);
    await signInDispatcher(page.request);
    await page.goto('/dispatch');
    await page.getByRole('button', { name: 'Сигналы', exact: true }).click();
    await page.locator('.filter-panel summary').click();
    const responseForPage = number => page.waitForResponse(response => {
      const url = new URL(response.url());
      return url.pathname === '/api/v1/dispatch/reports' && url.searchParams.get('service') === 'WASTEWATER'
        && (url.searchParams.get('page') || '1') === String(number);
    });
    const firstResponse = responseForPage(1);
    await page.getByRole('combobox', { name: 'Услуга', exact: true }).click();
    await page.getByRole('option', { name: 'Водоотведение', exact: true }).click();
    const response = await firstResponse;
    const first = await response.json();
    expect(first.count).toBeGreaterThanOrEqual(27);
    const pageSize = Number(new URL(response.url()).searchParams.get('page_size'));
    expect(pageSize).toBeGreaterThan(0);
    expect(first.results).toHaveLength(pageSize);
    expect(first.count).toBeGreaterThan(pageSize);
    await expect(page.locator('.queue-table tbody tr')).toHaveCount(first.results.length);
    const secondResponse = responseForPage(2);
    await page.getByRole('button', { name: 'Далее', exact: true }).click();
    const second = await (await secondResponse).json();
    expect(second.count).toBe(first.count);
    const previous = new Set(first.results.map(report => report.id));
    expect(second.results.some(report => previous.has(report.id))).toBe(false);
    await expect(page.locator('.queue-table tbody tr')).toHaveCount(second.results.length);
    const returnedResponse = responseForPage(1);
    await page.getByRole('button', { name: 'Назад', exact: true }).click();
    const returned = await (await returnedResponse).json();
    expect(returned.results.map(report => report.id)).toEqual(first.results.map(report => report.id));
  } finally { for (const context of actors) await context.close(); }
});

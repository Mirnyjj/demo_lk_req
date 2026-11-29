import { test, expect } from '@playwright/test';

test('an anonymous resident is redirected to sign in before sending a report', async ({ page }) => {
  await page.goto('/');
  await expect(page).toHaveURL(/\/login(?:\?|$)/);
  await expect(page.getByRole('button', { name: 'Войти', exact: true })).toBeVisible();
  await expect(page.locator('header nav a[href="/"]')).toHaveCount(0);
  const csrf = await page.request.get('/api/v1/public/session').then(r => r.json());
  expect(await page.request.post('/api/v1/public/reports', { headers: { 'X-CSRFToken': csrf.csrf_token }, data: {
    building_id: 1, service: 'HEATING', description: 'Нет отопления',
  } }).then(response => response.status())).toBe(401);
});

test('registration with an unknown house shows support and opens separate demo documents', async ({ page }) => {
  await page.goto('/login');
  await page.getByRole('button', { name: 'Регистрация', exact: true }).click();
  const query = page.getByRole('combobox', { name: 'Адрес дома' });
  const missing = 'Несуществующий адрес ' + crypto.randomUUID();
  await query.fill(missing);
  const support = page.getByRole('link', { name: 'Тепловая справочная служба' });
  await expect(support).toHaveAttribute('href', 'https://tss.tplusgroup.ru/');
  await expect(page.getByRole('button', { name: 'Создать личный кабинет' })).toBeDisabled();
  for (const [url, link] of [['/consent', 'Текст согласия'], ['/privacy', 'Политика обработки персональных данных']]) {
    const popup = page.context().waitForEvent('page');
    await page.locator('form').getByRole('link', { name: link, exact: true }).click();
    const document = await popup;
    await expect(document).toHaveURL(new RegExp(url + '$'));
    await expect(document.getByText('demo-2026-11-28', { exact: false })).toBeVisible();
    await document.close();
  }
  await expect(query).toHaveValue(missing);
});

test('registration connects selected services, sends a report and restores account history after login', async ({ page }) => {
  const suffix = crypto.randomUUID().slice(0, 8);
  const username = 'resident_' + suffix;
  const password = 'HeatDemo!29Pass';
  await page.goto('/login');
  await page.getByRole('button', { name: 'Регистрация', exact: true }).click();
  await page.getByLabel('ФИО', { exact: true }).fill('Иван Проверочный');
  await page.getByLabel('Email', { exact: true }).fill(username + '@example.test');
  await page.getByLabel('Логин', { exact: true }).fill(username);
  await page.getByLabel('Пароль', { exact: true }).fill(password);
  await page.getByRole('combobox', { name: 'Адрес дома' }).fill('г. Теплогород, ул. Солнечная, д. 10');
  await page.getByRole('option').first().click();
  await page.getByRole('checkbox', { name: 'Холодная вода', exact: true }).check();
  await expect(page.getByRole('button', { name: 'Создать личный кабинет' })).toBeDisabled();
  await page.getByRole('checkbox', { name: 'Даю согласие на обработку персональных данных', exact: true }).check();
  await page.getByRole('button', { name: 'Создать личный кабинет' }).click();
  await expect(page).toHaveURL(/\/account$/);
  await expect(page.locator('[data-account-number]')).not.toBeEmpty();
  await expect(page.locator('header nav a[href="/"]')).toHaveCount(0);
  await page.locator('header a.brand').click();
  await expect(page).toHaveURL(/\/account$/);
  await expect(page.locator('header a[href="/dispatch"]')).toHaveCount(0);
  await page.getByRole('link', { name: 'Новое обращение', exact: true }).click();
  await page.getByLabel('Что случилось?').fill('Нет холодной воды. Проверка ' + suffix);
  const posted = page.waitForResponse(r => r.url().endsWith('/public/reports') && r.request().method() === 'POST');
  await page.getByRole('button', { name: 'Отправить сообщение' }).click();
  const response = await posted;
  expect(response.status()).toBe(201);
  expect((await response.json()).service).toBe('COLD_WATER');
  await expect(page).toHaveURL(/\/report\//);
  await page.getByRole('link', { name: 'Личный кабинет', exact: true }).click();
  await expect(page.getByRole('link', { name: 'Открыть обращение' }).first()).toBeVisible();
  await page.getByRole('link', { name: 'Новое обращение', exact: true }).click();
  await expect(page.getByLabel('Что случилось?')).toHaveValue('');
  await page.getByRole('link', { name: 'Личный кабинет', exact: true }).click();
  await page.getByRole('button', { name: 'Выйти из кабинета' }).click();
  await expect(page).toHaveURL(/\/login/);
  await expect(page.locator('header nav a[href="/"]')).toHaveCount(0);
  await expect(page.locator('header a[href="/dispatch"]')).toBeVisible();
  await page.getByLabel('Логин', { exact: true }).fill(username);
  await page.getByLabel('Пароль', { exact: true }).fill(password);
  await page.getByRole('button', { name: 'Войти', exact: true }).click();
  await expect(page).toHaveURL(/\/account$/);
  await expect(page.getByRole('link', { name: 'Открыть обращение' }).first()).toBeVisible();
  await expect(page.locator('header a[href="/dispatch"]')).toHaveCount(0);
});

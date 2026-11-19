import { expect, test } from '@playwright/test';
import { signInDispatcher } from './heatmap-fixtures.mjs';

const queues = ['Инциденты', 'Сигналы', 'Ремонты'];
const dimensions = [360, 390, 768, 1024, 1440];

async function chooseLongest(page, trigger) {
  await trigger.press('Enter');
  const list = page.getByRole('listbox');
  await expect(list).toBeInViewport({ ratio: 0.95 });
  const options = list.getByRole('option');
  const labels = await options.allTextContents();
  const longest = labels.reduce(
    (best, label, index) => (label.length > labels[best].length ? index : best),
    0,
  );
  await options.nth(longest).click();
  await expect(list).toBeHidden();
  await expect(trigger).toBeFocused();
}

async function measureOverflow(filters) {
  return filters.evaluate((fieldset) => {
    const bounds = fieldset.getBoundingClientRect();
    const panel = fieldset.closest('.queue-panel').getBoundingClientRect();
    const overflow = Array.from(fieldset.querySelectorAll('input, select, button'), (control) => {
      const rect = control.getBoundingClientRect();
      const field = control.closest('.field')?.getBoundingClientRect() ?? bounds;
      const right = Math.min(field.right, bounds.right, panel.right, innerWidth);
      const left = Math.max(field.left, bounds.left, panel.left, 0);
      const excess = Math.max(left - rect.left, rect.right - right);
      return { control: control.id || control.tagName, excess: Math.round(excess * 100) / 100 };
    });
    return overflow.filter(({ excess }) => excess > 1);
  });
}

for (const width of dimensions) {
  test(`queue filters stay within their panel at ${width}px`, async ({ page }) => {
    await signInDispatcher(page.request);
    await page.setViewportSize({ width, height: 850 });
    await page.goto('/dispatch');
    const navigation = page.getByRole('navigation', { name: 'Очереди диспетчера' });
    const panel = page.locator('.queue-panel');
    const filters = panel.locator('fieldset');
    const map = page.locator('.map-panel');

    for (const queue of queues) {
      await navigation.getByRole('button', { name: queue }).click();
      await expect(map).toBeHidden();
      if (!(await filters.isVisible())) await panel.locator('summary').click();
      await chooseLongest(page, filters.locator('#filter-state'));
      await chooseLongest(page, filters.locator('#filter-service'));

      const dates = filters.locator('input[type="datetime-local"]');
      if (queue !== 'Ремонты') {
        await dates.nth(0).fill('2026-11-18T08:30');
        await dates.nth(1).fill('2026-11-19T18:45');
      }
      expect.soft(await measureOverflow(filters), `${queue}, map closed`).toEqual([]);

      if (queue !== 'Ремонты') {
        const mapToggle = panel.getByRole('button', { name: 'Карта', exact: true });
        await mapToggle.click();
        await expect(map).toBeVisible();
        expect.soft(await measureOverflow(filters), `${queue}, map open`).toEqual([]);

        const service = filters.locator('#filter-service');
        await service.press('Enter');
        await expect(page.getByRole('listbox')).toBeInViewport({ ratio: 0.95 });
        await page.keyboard.press('Escape');
        await expect(page.getByRole('listbox')).toBeHidden();
        await expect(service).toBeFocused();
        await panel.getByRole('button', { name: 'Скрыть карту', exact: true }).click();
      }
    }
  });
}

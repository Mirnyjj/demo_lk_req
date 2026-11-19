import { expect } from '@playwright/test';
import { randomUUID } from 'node:crypto';
import { signInDispatcher } from './heatmap-fixtures.mjs';

export async function liveActors(browser, baseURL) {
  const reader = await browser.newContext({ baseURL });
  const writer = await browser.newContext({ baseURL });
  await signInDispatcher(reader.request);
  const csrf = await writer.request.get('/api/v1/public/session').then(response => response.json());
  const login = await writer.request.post('/api/v1/session/login', {
    headers: { 'X-CSRFToken': csrf.csrf_token },
    data: { username: process.env.DEMO_DISPATCHER2_USERNAME, password: process.env.DEMO_DISPATCHER2_PASSWORD },
  });
  expect(login.ok()).toBe(true);
  await reader.addInitScript(() => {
    const NativeSocket = window.WebSocket;
    window.__liveSockets = [];
    window.WebSocket = class extends NativeSocket {
      constructor(...args) {
        super(...args);
        window.__liveSockets.push(this);
      }
    };
  });
  const page = await reader.newPage();
  const messages = [];
  page.on('websocket', socket => {
    if (!socket.url().endsWith('/ws/dispatch/')) return;
    socket.on('framereceived', ({ payload }) => {
      try { messages.push(JSON.parse(payload.toString())); } catch { /* Other protocol frames. */ }
    });
  });
  await page.goto('/dispatch');
  await page.getByRole('button', { name: 'Ремонты', exact: true }).click();
  await expect(page.locator('.connection.online')).toBeVisible();
  return { reader, writer, page, messages, close: async () => { await reader.close(); await writer.close(); } };
}

export async function write(request, path, data, method = 'POST') {
  const csrf = await request.get('/api/v1/public/session').then(response => response.json());
  const response = await request.fetch(path, {
    method, data, headers: { 'X-CSRFToken': csrf.csrf_token },
  });
  expect(response.ok()).toBe(true);
  return response.json();
}

export async function makeRepair(request) {
  const houses = await request.get('/api/v1/public/addresses?q=Солнечная').then(response => response.json());
  return write(request, '/api/v1/dispatch/repairs', {
    service: 'HEATING', type: 'PLANNED', building_ids: [houses[0].id],
    description: 'Live ремонт ' + randomUUID(), source: 'Вторая сессия',
  });
}

export async function changeRepair(request, repair, values) {
  return write(request, `/api/v1/dispatch/repairs/${repair.id}`, { version: repair.version, ...values }, 'PATCH');
}

export async function endActiveRepair(request, id) {
  if (!id) return;
  const repair = await request.get(`/api/v1/dispatch/repairs/${id}`).then(response => response.json());
  if (['ACTIVE', 'SCHEDULED'].includes(repair.status)) await changeRepair(request, repair, { status: 'CANCELLED' });
}

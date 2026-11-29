import { randomUUID } from 'node:crypto';
import { existsSync } from 'node:fs';
import { expect, request as playwrightRequest } from '@playwright/test';
import { consentVersion } from './acceptance-fixtures.mjs';

const envFile = new URL('../../../.env', import.meta.url);
if (existsSync(envFile)) process.loadEnvFile(envFile);

async function csrf(request) {
  const response = await request.get('/api/v1/public/session');
  expect(response.ok()).toBe(true);
  return { 'X-CSRFToken': (await response.json()).csrf_token };
}

export async function signInDispatcher(request) {
  const username = process.env.DEMO_DISPATCHER1_USERNAME;
  const password = process.env.DEMO_DISPATCHER1_PASSWORD;
  if (!username || !password) throw new Error('Set the demo dispatcher credentials.');
  const response = await request.post('/api/v1/session/login', {
    data: { username, password }, headers: await csrf(request),
  });
  expect(response.ok()).toBe(true);
}

export async function createHouse(request, district, longitude, services) {
  const response = await request.post('/api/v1/dispatch/buildings', {
    headers: await csrf(request),
    data: {
      city: district.city, district_id: district.id, street: 'Проверочная ' + randomUUID().slice(0, 12),
      number: '42', longitude, latitude: 53.194, services,
    },
  });
  expect(response.status()).toBe(201);
  return response.json();
}

export async function submitPowerReport(baseURL, buildingId, mapPath) {
  const resident = await playwrightRequest.newContext({ baseURL });
  try {
    const username = 'heatreporter_' + randomUUID().slice(0, 12);
    const enrolled = await resident.post('/api/v1/resident/register', {
      headers: await csrf(resident),
      data: {
        username, password: 'HeatDemo!29Pass', full_name: 'Тестовый Житель',
        email: username + '@example.test', building_id: buildingId, services: ['POWER'],
        consent_version: consentVersion,
      },
    });
    expect(enrolled.status()).toBe(201);
    expect((await resident.get(mapPath)).status()).toBe(403);
    const report = await resident.post('/api/v1/public/reports', {
      headers: { ...await csrf(resident), 'Idempotency-Key': randomUUID() },
      data: { building_id: buildingId, service: 'POWER', description: 'Нет электричества в доме.' },
    });
    expect(report.status()).toBe(201);
  } finally {
    await resident.dispose();
  }
}

export function heatPixels(canvas) {
  return canvas.evaluate(element => {
    const pixels = element.getContext('2d').getImageData(0, 0, element.width, element.height).data;
    let green = 0;
    let warm = 0;
    for (let i = 0; i < pixels.length; i += 4) {
      if (pixels[i + 3] < 120) continue;
      if (pixels[i] < 60 && pixels[i + 1] > 130) green++;
      if (pixels[i] > 125 && pixels[i] > pixels[i + 2] * 2) warm++;
    }
    return { green, warm };
  });
}

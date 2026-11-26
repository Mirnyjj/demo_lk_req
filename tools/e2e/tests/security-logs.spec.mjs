import { test, expect } from '@playwright/test';
import { spawnSync } from 'node:child_process';
import { mkdtempSync, readFileSync, writeFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { basename, dirname, join, resolve } from 'node:path';
import { randomUUID } from 'node:crypto';

function docker(...args) {
  const result = spawnSync('docker', args, { encoding: 'utf8' });
  if (result.status !== 0) throw new Error(`Docker ${args[0]} failed: ${result.stderr}`);
  return (result.stdout || '') + (result.stderr || '');
}

test('upstream failure keeps opaque status tokens out of nginx logs', async ({ request }) => {
  const directory = mkdtempSync(join(tmpdir(), 'heat-nginx-'));
  const name = 'heat-nginx-audit-' + randomUUID();
  const config = readFileSync(new URL('../../../infra/nginx.conf', import.meta.url), 'utf8')
    .replaceAll('proxy_pass http://web:8000;', 'proxy_pass http://127.0.0.1:9;');
  const path = join(directory, 'default.conf');
  writeFileSync(path, config);
  let created = false;
  try {
    docker('create', '--name', name, '--publish', '127.0.0.1::80',
      'heat-dispatcher-frontend:' + (process.env.IMAGE_TAG || 'local'));
    created = true;
    docker('cp', path, name + ':/etc/nginx/conf.d/default.conf');
    docker('start', name);
    const endpoint = 'http://' + docker('port', name, '80/tcp').trim();
    const canary = 'owned-audit-secret-' + randomUUID();
    await expect.poll(async () => {
      try { return (await request.get(endpoint + '/api/v1/public/reports/' + canary + '/status')).status(); }
      catch { return 0; }
    }, { timeout: 10000 }).toBe(502);
    await expect.poll(() => docker('logs', name).includes('502'), { timeout: 3000 }).toBe(true);
    expect(docker('logs', name).includes(canary)).toBe(false);
  } finally {
    if (created) docker('rm', '--force', name);
    if (dirname(resolve(directory)) !== resolve(tmpdir()) || !basename(directory).startsWith('heat-nginx-')) {
      throw new Error('Unexpected temporary configuration directory');
    }
    rmSync(directory, { recursive: true, force: true });
  }
});

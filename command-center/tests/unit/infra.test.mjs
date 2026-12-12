import test from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { createLogger, redact } from '../../lib/observability/log.mjs';
import { createRateLimiter } from '../../lib/http/rate-limit.mjs';
import { readZabbixToken, validateConfig } from '../../lib/config.mjs';

test('redação remove segredos por nome de campo e tokens Bearer em texto', () => {
  const out = /** @type {any} */ (redact({
    user: 'ana',
    password: 'x',
    headers: { Authorization: 'Bearer abc', cookie: 'vcc_session=1' },
    message: 'falha com Bearer abcdef123',
    nested: { zabbixToken: 'segredo' },
  }));
  assert.equal(out.user, 'ana');
  assert.equal(out.password, '[redigido]');
  assert.equal(out.headers.Authorization, '[redigido]');
  assert.equal(out.headers.cookie, '[redigido]');
  assert.equal(out.message, 'falha com Bearer [redigido]');
  assert.equal(out.nested.zabbixToken, '[redigido]');
});

test('logger escreve JSON por linha e respeita o nível', () => {
  const lines = [];
  const log = createLogger({ level: 'info', write: line => lines.push(line), now: () => 0 });
  log.debug('ignorado');
  log.info('evento', { token: 'x' });
  log.audit('login', { user: 'ana' });
  assert.equal(lines.length, 2);
  const first = JSON.parse(lines[0]);
  assert.equal(first.event, 'evento');
  assert.equal(first.token, '[redigido]');
  assert.equal(JSON.parse(lines[1]).action, 'login');
});

test('rate limit bloqueia após o limite e libera depois da janela', () => {
  let now = 0;
  const limiter = createRateLimiter({ limit: 2, windowMs: 1000, now: () => now });
  assert.ok(limiter.hit('k').allowed);
  assert.ok(limiter.hit('k').allowed);
  assert.equal(limiter.hit('k').allowed, false);
  assert.ok(limiter.blocked('k'));
  now = 1500;
  assert.ok(limiter.hit('k').allowed);
});

test('configuração de produção exige usuários e recusa fixtures e bind público', () => {
  assert.throws(() => validateConfig({}), /usersFile/);
  assert.throws(() => validateConfig({ usersFile: '/x', fixtures: true }), /fixtures/);
  assert.throws(() => validateConfig({ usersFile: '/x', bind: '0.0.0.0' }), /loopback/);
  assert.throws(() => validateConfig({ usersFile: '/x', port: 80 }), /port/);
  assert.throws(() => validateConfig({ usersFile: '/x', zabbix: { url: 'http://u:p@127.0.0.1/api_jsonrpc.php' } }), /credenciais/);
  assert.throws(() => validateConfig({ usersFile: '/x', zabbix: { url: 'file:///etc/passwd' } }), /http/);
  assert.throws(() => validateConfig({ usersFile: '/x', zabbix: { hostIds: ['1 OR 1'] } }), /numéricos/);
  const config = validateConfig({ usersFile: '/x', zabbix: { url: 'http://127.0.0.1:18080/api_jsonrpc.php', hostIds: [10660] } });
  assert.equal(config.environment, 'production');
  assert.equal(config.secureCookies, true);
  assert.deepEqual(config.zabbix.hostIds, ['10660']);
});

test('modo dev usa fixtures e não exige arquivo de usuários', () => {
  const config = validateConfig({}, { dev: true });
  assert.equal(config.environment, 'development');
  assert.equal(config.fixtures, true);
  assert.equal(config.secureCookies, false);
});

test('token do Zabbix vem do diretório de credenciais e é validado', () => {
  const dir = mkdtempSync(join(tmpdir(), 'vcc-'));
  const config = validateConfig({}, { dev: true });
  assert.equal(readZabbixToken(config, {}), null);
  writeFileSync(join(dir, 'zabbix-token'), `${'a'.repeat(64)}\n`);
  assert.equal(readZabbixToken(config, { CREDENTIALS_DIRECTORY: dir }), 'a'.repeat(64));
  writeFileSync(join(dir, 'zabbix-token'), 'token com espaço');
  assert.throws(() => readZabbixToken(config, { CREDENTIALS_DIRECTORY: dir }), /Formato/);
});

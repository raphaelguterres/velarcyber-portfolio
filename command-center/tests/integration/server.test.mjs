// Sobe o servidor real em porta efêmera com um Zabbix simulado (também real, em loopback).

import test from 'node:test';
import assert from 'node:assert/strict';
import { createServer, request as httpRequest } from 'node:http';
import { createApp } from '../../lib/app.mjs';
import { validateConfig } from '../../lib/config.mjs';
import { createLogger } from '../../lib/observability/log.mjs';
import { createMetrics } from '../../lib/observability/metrics.mjs';
import { createUserStore } from '../../lib/auth/users.mjs';
import { hashPassword } from '../../lib/auth/passwords.mjs';
import { createZabbixClient } from '../../lib/integrations/zabbix/client.mjs';

const TOKEN = 'z'.repeat(64);
const PASSWORD = 'senha-de-teste-longa';

/** @param {import('node:http').Server} server */
const listen = server => new Promise(resolve => server.listen(0, '127.0.0.1', () => resolve(/** @type {any} */ (server.address()).port)));

async function setup() {
  // Zabbix simulado
  const zabbixCalls = [];
  const zabbix = createServer(async (request, response) => {
    let body = '';
    for await (const chunk of request) body += chunk;
    const rpc = JSON.parse(body);
    zabbixCalls.push({ method: rpc.method, auth: request.headers.authorization });
    const results = {
      'host.get': [{ hostid: '10660', host: 'velar-vps', name: 'VELAR VPS', status: '0', active_available: '1' }],
      'problem.get': [{ eventid: '77', objectid: '5', name: '<img src=x onerror=alert(1)>', severity: '4', clock: String(Math.floor(Date.now() / 1000) - 60), acknowledged: '0', suppressed: '0', tags: [] }],
      'trigger.get': [{ triggerid: '5', hosts: [{ hostid: '10660', name: 'VELAR VPS' }] }],
      'item.get': rpc.params?.search ? [
        { itemid: '20', key_: 'velar.docker.state[web]', lastvalue: 'running', lastclock: String(Math.floor(Date.now() / 1000)), units: '', value_type: '1', delay: '0', state: '0' },
        { itemid: '21', key_: 'velar.wazuh.status', lastvalue: 'disconnected', lastclock: String(Math.floor(Date.now() / 1000)), units: '', value_type: '1', delay: '0', state: '0' },
      ] : [{ itemid: '1', key_: 'system.cpu.util', name: 'CPU', lastvalue: '9.5', lastclock: String(Math.floor(Date.now() / 1000)), units: '%', value_type: '0', delay: '1m', state: '0' }],
    };
    response.writeHead(200, { 'Content-Type': 'application/json' });
    response.end(JSON.stringify({ jsonrpc: '2.0', id: rpc.id, result: results[rpc.method] ?? [] }));
  });
  const zabbixPort = await listen(zabbix);

  let handler = (/** @type {any} */ _req, /** @type {any} */ res) => res.end();
  const server = createServer((req, res) => handler(req, res));
  const port = await listen(server);
  const lines = [];
  const config = validateConfig({
    environment: 'production', usersFile: '/nao-usado', port, secureCookies: false,
    zabbix: { url: `http://127.0.0.1:${zabbixPort}/api_jsonrpc.php`, hostIds: ['10660'] },
  });
  const hash = await hashPassword(PASSWORD, { N: 2 ** 14 });
  const users = createUserStore(new Map([
    ['ana', { username: 'ana', role: 'admin', password: hash, disabled: false }],
    ['leo', { username: 'leo', role: 'viewer', password: hash, disabled: false }],
  ]));
  const logger = createLogger({ level: 'debug', write: line => lines.push(line) });
  const metrics = createMetrics();
  const client = createZabbixClient({ url: config.zabbix.url, token: TOKEN, logger, metrics });
  const app = createApp({ config, users, logger, metrics, zabbix: client });
  handler = app.handle;
  return {
    port, lines, zabbixCalls,
    close: () => { app.close(); server.close(); zabbix.close(); },
  };
}

/**
 * @param {number} port
 * @param {string} path
 * @param {{ method?: string, headers?: Record<string, string>, body?: unknown }} [options]
 */
function call(port, path, options = {}) {
  return new Promise((resolve, reject) => {
    const body = options.body === undefined ? undefined : JSON.stringify(options.body);
    const req = httpRequest({
      host: '127.0.0.1', port, path, method: options.method || 'GET',
      headers: { Host: `127.0.0.1:${port}`, ...(body ? { 'Content-Type': 'application/json' } : {}), ...options.headers },
    }, res => {
      let text = '';
      res.on('data', chunk => { text += chunk; });
      res.on('end', () => {
        let json = null;
        try { json = JSON.parse(text); } catch { /* não-JSON */ }
        resolve({ status: res.statusCode, headers: res.headers, text, json });
      });
    });
    req.on('error', reject);
    if (body) req.write(body);
    req.end();
  });
}

/** @param {number} port @param {string} user */
async function login(port, user = 'ana') {
  const res = /** @type {any} */ (await call(port, '/api/v1/auth/login', {
    method: 'POST', body: { username: user, password: PASSWORD }, headers: { Origin: `http://127.0.0.1:${port}` },
  }));
  assert.equal(res.status, 200, res.text);
  const cookie = String(res.headers['set-cookie'][0]).split(';')[0];
  return { cookie, csrf: res.json.csrf };
}

test('servidor: segurança, autenticação, papéis e dados', async t => {
  const env = await setup();
  t.after(env.close);
  const { port } = env;

  await t.test('cabeçalhos de segurança e health', async () => {
    const res = /** @type {any} */ (await call(port, '/healthz'));
    assert.equal(res.status, 200);
    assert.match(res.headers['content-security-policy'], /default-src 'none'/);
    assert.match(res.headers['content-security-policy'], /script-src 'self'/);
    assert.doesNotMatch(res.headers['content-security-policy'], /unsafe/);
    assert.equal(res.headers['x-frame-options'], 'DENY');
    assert.equal(res.headers['cache-control'], 'no-store');
    assert.ok(res.headers['x-request-id']);
  });

  await t.test('Host desconhecido (DNS rebinding) é recusado', async () => {
    const res = /** @type {any} */ (await call(port, '/healthz', { headers: { Host: 'evil.example:80' } }));
    assert.equal(res.status, 403);
  });

  await t.test('requisição cross-site é recusada', async () => {
    const res = /** @type {any} */ (await call(port, '/', { headers: { 'Sec-Fetch-Site': 'cross-site' } }));
    assert.equal(res.status, 403);
  });

  await t.test('página inicial e arquivos estáticos; caminho fora da lista dá 404', async () => {
    assert.equal((/** @type {any} */ (await call(port, '/'))).status, 200);
    assert.equal((/** @type {any} */ (await call(port, '/app.mjs'))).status, 200);
    assert.equal((/** @type {any} */ (await call(port, '/../server.mjs'))).status, 404);
    assert.equal((/** @type {any} */ (await call(port, '/lib/../../package.json'))).status, 404);
  });

  await t.test('API sem sessão responde 401', async () => {
    for (const path of ['/api/v1/overview', '/api/v1/operations', '/api/v1/problems', '/api/v1/admin/integrations', '/api/v1/auth/session', '/api/v1/stream']) {
      assert.equal((/** @type {any} */ (await call(port, path))).status, 401, path);
    }
  });

  await t.test('login sem Origin é recusado (CSRF)', async () => {
    const res = /** @type {any} */ (await call(port, '/api/v1/auth/login', { method: 'POST', body: { username: 'ana', password: PASSWORD } }));
    assert.equal(res.status, 403);
  });

  await t.test('login com senha errada: 401 genérico e auditoria', async () => {
    const res = /** @type {any} */ (await call(port, '/api/v1/auth/login', {
      method: 'POST', body: { username: 'ana', password: 'errada-mas-longa' }, headers: { Origin: `http://127.0.0.1:${port}` },
    }));
    assert.equal(res.status, 401);
    assert.equal(res.json.error.code, 'invalid_credentials');
    const missing = /** @type {any} */ (await call(port, '/api/v1/auth/login', {
      method: 'POST', body: { username: 'ninguem', password: 'errada-mas-longa' }, headers: { Origin: `http://127.0.0.1:${port}` },
    }));
    assert.equal(missing.json.error.message, res.json.error.message, 'mesma mensagem para usuário inexistente');
    assert.ok(env.lines.some(line => line.includes('"action":"login_failed"')));
  });

  await t.test('força bruta é limitada por usuário', async () => {
    let last;
    for (let i = 0; i < 6; i += 1) {
      last = /** @type {any} */ (await call(port, '/api/v1/auth/login', {
        method: 'POST', body: { username: 'leo', password: `tentativa-${i}-longa` }, headers: { Origin: `http://127.0.0.1:${port}` },
      }));
    }
    assert.equal(last.status, 429);
  });

  await t.test('admin acessa overview com dados reais normalizados', async () => {
    const { cookie } = await login(port, 'ana');
    const res = /** @type {any} */ (await call(port, '/api/v1/overview', { headers: { Cookie: cookie } }));
    assert.equal(res.status, 200);
    assert.equal(res.json.meta.source, 'zabbix');
    assert.equal(res.json.data.problems.total, 1);
    assert.equal(res.json.data.problems.counts.high, 1);
    assert.equal(res.json.data.metrics.cpu.value, 9.5);
    assert.equal(res.json.data.metrics.memory_used_pct.state, 'not_collected');
    assert.equal(res.json.data.metrics.memory_used_pct.value, null);
    assert.ok(env.zabbixCalls.every(item => item.method === 'apiinfo.version' || item.auth === `Bearer ${TOKEN}`));
  });

  await t.test('parâmetros inválidos e host fora do escopo', async () => {
    const { cookie } = await login(port, 'ana');
    assert.equal((/** @type {any} */ (await call(port, '/api/v1/problems?severity_min=9', { headers: { Cookie: cookie } }))).status, 400);
    assert.equal((/** @type {any} */ (await call(port, '/api/v1/hosts/99999/metrics', { headers: { Cookie: cookie } }))).status, 404);
    assert.equal((/** @type {any} */ (await call(port, '/api/v1/hosts/10660/metrics', { headers: { Cookie: cookie } }))).status, 200);
  });

  await t.test('o token do Zabbix nunca sai do servidor', async () => {
    const { cookie } = await login(port, 'ana');
    for (const path of ['/api/v1/overview', '/api/v1/problems', '/api/v1/hosts', '/api/v1/admin/integrations', '/api/v1/auth/session', '/', '/app.mjs']) {
      const res = /** @type {any} */ (await call(port, path, { headers: { Cookie: cookie } }));
      assert.ok(!res.text.includes(TOKEN), `token no corpo de ${path}`);
      assert.ok(!JSON.stringify(res.headers).includes(TOKEN), `token nos cabeçalhos de ${path}`);
    }
    assert.ok(!env.lines.some(line => line.includes(TOKEN)), 'token nos logs');
  });

  await t.test('operações: exige sessão e devolve Docker, backup e segurança', async () => {
    assert.equal((/** @type {any} */ (await call(port, '/api/v1/operations'))).status, 401);
    const { cookie } = await login(port, 'ana');
    const res = /** @type {any} */ (await call(port, '/api/v1/operations', { headers: { Cookie: cookie } }));
    assert.equal(res.status, 200);
    assert.equal(res.json.meta.source, 'zabbix');
    assert.equal(res.json.data.host_id, '10660');
    assert.deepEqual(res.json.data.docker.containers.map((/** @type {any} */ c) => [c.name, c.status]), [['web', 'ok']]);
    assert.equal(res.json.data.security.wazuh_agent.status, 'critical');
    assert.equal(res.json.data.backups.local.status, 'not_collected');
    assert.equal(res.json.data.backups.local.age_s, null);
  });

  await t.test('rota inexistente da API dá 404', async () => {
    const { cookie } = await login(port, 'ana');
    assert.equal((/** @type {any} */ (await call(port, '/api/v1/nao-existe', { headers: { Cookie: cookie } }))).status, 404);
  });

  await t.test('logout exige CSRF e encerra a sessão', async () => {
    const { cookie, csrf } = await login(port, 'ana');
    const origin = `http://127.0.0.1:${port}`;
    const noToken = /** @type {any} */ (await call(port, '/api/v1/auth/logout', { method: 'POST', body: {}, headers: { Cookie: cookie, Origin: origin } }));
    assert.equal(noToken.status, 403);
    const out = /** @type {any} */ (await call(port, '/api/v1/auth/logout', { method: 'POST', body: {}, headers: { Cookie: cookie, Origin: origin, 'X-CSRF-Token': csrf } }));
    assert.equal(out.status, 200);
    assert.equal((/** @type {any} */ (await call(port, '/api/v1/overview', { headers: { Cookie: cookie } }))).status, 401);
  });

  await t.test('corpo grande e tipo errado são recusados', async () => {
    const origin = `http://127.0.0.1:${port}`;
    const big = /** @type {any} */ (await call(port, '/api/v1/auth/login', { method: 'POST', body: { username: 'a', password: 'x'.repeat(5000) }, headers: { Origin: origin } }));
    assert.equal(big.status, 413);
    const wrongType = /** @type {any} */ (await call(port, '/api/v1/auth/login', { method: 'POST', body: { a: 1 }, headers: { Origin: origin, 'Content-Type': 'text/plain' } }));
    assert.equal(wrongType.status, 415);
  });
});

test('servidor: viewer é barrado na administração', async t => {
  const env = await setup();
  t.after(env.close);
  const { cookie } = await login(env.port, 'leo');
  const res = /** @type {any} */ (await call(env.port, '/api/v1/admin/integrations', { headers: { Cookie: cookie } }));
  assert.equal(res.status, 403);
  assert.ok(env.lines.some(line => line.includes('"action":"access_denied"')));
  assert.equal((/** @type {any} */ (await call(env.port, '/api/v1/overview', { headers: { Cookie: cookie } }))).status, 200);
});

import test from 'node:test';
import assert from 'node:assert/strict';
import { createZabbixClient, stableKey, ZabbixError } from '../../lib/integrations/zabbix/client.mjs';
import { countBySeverity, delayMs, normalizeItem, normalizeProblems } from '../../lib/integrations/zabbix/normalize.mjs';
import { createFixtureZabbix } from '../../lib/integrations/zabbix/fixture.mjs';
import { createMonitoringService } from '../../lib/domain/monitoring.mjs';

const TOKEN = 'f'.repeat(64);

/**
 * fetch simulado: recebe uma lista de respostas (objeto JSON-RPC, Error, ou função).
 * @param {Array<any>} script
 */
function fakeFetch(script) {
  const calls = [];
  const impl = async (url, init) => {
    calls.push({ url, init, body: JSON.parse(init.body) });
    const step = script.length > 1 ? script.shift() : script[0];
    if (step instanceof Error) throw step;
    if (typeof step === 'function') return step(init);
    const { status = 200, body } = step;
    return new Response(typeof body === 'string' ? body : JSON.stringify(body), { status });
  };
  return { impl: /** @type {typeof fetch} */ (/** @type {unknown} */ (impl)), calls };
}

const ok = result => ({ body: { jsonrpc: '2.0', id: 1, result } });

function client(script, extra = {}) {
  const fetch = fakeFetch(script);
  let now = 1_000_000;
  const c = createZabbixClient({
    url: 'http://127.0.0.1:18080/api_jsonrpc.php', token: TOKEN, fetchImpl: fetch.impl,
    backoffMs: [1, 1], now: () => now, ...extra,
  });
  return { c, fetch, advance: ms => { now += ms; } };
}

test('envia token Bearer, redirect error e JSON-RPC 2.0', async () => {
  const { c, fetch } = client([ok([{ hostid: '1' }])]);
  const { result, meta } = await c.call('host.get', { output: ['hostid'] });
  assert.deepEqual(result, [{ hostid: '1' }]);
  assert.equal(meta.cached, false);
  const { init, body } = fetch.calls[0];
  assert.equal(init.headers.Authorization, `Bearer ${TOKEN}`);
  assert.equal(init.redirect, 'error');
  assert.equal(body.jsonrpc, '2.0');
  assert.equal(body.method, 'host.get');
  assert.equal(c.status().state, 'ok');
});

test('apiinfo.version não envia token', async () => {
  const { c, fetch } = client([ok('8.0.0')]);
  await c.call('apiinfo.version');
  assert.equal(fetch.calls[0].init.headers.Authorization, undefined);
});

test('métodos fora da lista são recusados antes da rede', async () => {
  const { c, fetch } = client([ok([])]);
  for (const method of ['user.get', 'host.update', 'event.acknowledge', 'script.execute']) {
    await assert.rejects(c.call(method), error => error instanceof ZabbixError && error.kind === 'method_not_allowed');
  }
  assert.equal(fetch.calls.length, 0);
});

test('cache por TTL e single-flight para chamadas simultâneas', async () => {
  const { c, fetch, advance } = client([ok([1])]);
  const [a, b] = await Promise.all([c.call('host.get', { a: 1, b: 2 }), c.call('host.get', { b: 2, a: 1 })]);
  assert.equal(fetch.calls.length, 1, 'parâmetros equivalentes compartilham a requisição');
  assert.deepEqual(a.result, b.result);
  const cached = await c.call('host.get', { a: 1, b: 2 }, { ttlMs: 60_000 });
  assert.equal(cached.meta.cached, true);
  advance(61_000);
  await c.call('host.get', { a: 1, b: 2 }, { ttlMs: 60_000 });
  assert.equal(fetch.calls.length, 2);
});

test('retry apenas em falha de rede, com sucesso na segunda tentativa', async () => {
  const { c, fetch } = client([new TypeError('fetch failed'), ok(['ok'])]);
  const { result } = await c.call('host.get');
  assert.deepEqual(result, ['ok']);
  assert.equal(fetch.calls.length, 2);
});

test('erro JSON-RPC não é repetido', async () => {
  const { c, fetch } = client([{ body: { jsonrpc: '2.0', id: 1, error: { code: -32602, message: 'Invalid params.', data: 'x' } } }]);
  await assert.rejects(c.call('host.get'), error => error.kind === 'rpc');
  assert.equal(fetch.calls.length, 1);
  assert.equal(c.status().state, 'degraded');
});

test('token recusado vira auth_error e não serve dados antigos', async () => {
  const { c, advance } = client([ok([1]), { body: { jsonrpc: '2.0', id: 1, error: { code: -32602, message: 'Invalid params.', data: 'Not authorized.' } } }]);
  await c.call('host.get', {}, { ttlMs: 10 });
  advance(100);
  await assert.rejects(c.call('host.get', {}, { ttlMs: 10 }), error => error.kind === 'auth');
  assert.equal(c.status().state, 'auth_error');
});

test('HTTP 401 vira auth', async () => {
  const { c } = client([{ status: 401, body: '' }]);
  await assert.rejects(c.call('host.get'), error => error.kind === 'auth');
});

test('resposta acima do limite é rejeitada', async () => {
  const { c } = client([ok('x'.repeat(5000))], { maxBytes: 1000 });
  await assert.rejects(c.call('host.get'), error => error.kind === 'too_large');
});

test('resposta que não é JSON é inválida', async () => {
  const { c } = client([{ body: '<html>login</html>' }]);
  await assert.rejects(c.call('host.get'), error => error.kind === 'invalid');
});

test('circuit breaker abre, serve dado antigo marcado e se recupera', async () => {
  const fail = new TypeError('fetch failed');
  const { c, fetch, advance } = client([ok(['v1']), fail], { retries: 0, failureThreshold: 2, cooldownMs: 30_000 });
  await c.call('host.get', {}, { ttlMs: 1000 });
  advance(2000);
  const first = await c.call('host.get', {}, { ttlMs: 1000 });
  assert.equal(first.meta.stale, true, 'falha com cache serve dado antigo');
  await c.call('host.get', {}, { ttlMs: 1000 });
  assert.equal(c.status().breaker, 'open');
  assert.equal(c.status().state, 'unavailable');
  const before = fetch.calls.length;
  const whileOpen = await c.call('host.get', {}, { ttlMs: 1000 });
  assert.equal(whileOpen.meta.stale, true);
  assert.equal(fetch.calls.length, before, 'circuito aberto não chama o Zabbix');
  advance(31_000);
  assert.equal(c.status().breaker, 'half_open');
});

test('sem configuração, a integração reporta not_configured', async () => {
  const c = createZabbixClient({ url: null, token: null });
  assert.equal(c.status().state, 'not_configured');
  await assert.rejects(c.call('host.get'), error => error.kind === 'not_configured');
});

test('stableKey ignora a ordem das chaves', () => {
  assert.equal(stableKey({ b: [1, { d: 1, c: 2 }], a: 1 }), stableKey({ a: 1, b: [1, { c: 2, d: 1 }] }));
});

test('normalização de item: ausência não vira zero e dado velho é marcado', () => {
  const now = 1_000_000_000;
  const base = { itemid: '1', key_: 'system.cpu.util', name: 'CPU', units: '%', value_type: '0', delay: '1m', state: '0' };
  assert.equal(normalizeItem({ ...base, lastvalue: '12.5', lastclock: String(now / 1000 - 30) }, now).state, 'fresh');
  assert.equal(normalizeItem({ ...base, lastvalue: '12.5', lastclock: String(now / 1000 - 600) }, now).state, 'stale');
  const empty = normalizeItem({ ...base, lastvalue: '', lastclock: '0' }, now);
  assert.equal(empty.state, 'no_data');
  assert.equal(empty.value, null);
  const unsupported = normalizeItem({ ...base, state: '1', error: 'Cannot obtain', lastvalue: '0', lastclock: String(now / 1000) }, now);
  assert.equal(unsupported.state, 'unsupported');
  assert.equal(unsupported.value, null);
  assert.equal(delayMs('{$INTERVAL}'), null);
  assert.equal(delayMs('5m'), 300_000);
});

test('normalização de problemas ordena por severidade e conta corretamente', () => {
  const items = normalizeProblems([
    { eventid: '1', objectid: '10', name: 'a', severity: '2', clock: '100', acknowledged: '0', suppressed: '0' },
    { eventid: '2', objectid: '11', name: 'b', severity: '5', clock: '50', acknowledged: '1', suppressed: '0' },
    { eventid: 'x', objectid: '12', name: 'inválido', severity: '5', clock: '50' },
  ], new Map([['10', [{ id: '7', name: 'VPS' }]]]), 200_000);
  assert.deepEqual(items.map(item => item.id), ['2', '1']);
  assert.equal(items[0].severity, 'disaster');
  assert.equal(items[0].acknowledged, true);
  assert.equal(items[1].hosts[0].name, 'VPS');
  assert.equal(countBySeverity(items).disaster, 1);
  assert.equal(countBySeverity(items).warning, 1);
});

test('serviço de monitoramento com fixtures marca a origem como fixture', async () => {
  const service = createMonitoringService(createFixtureZabbix(), { hostIds: [] });
  const overview = await service.overview();
  assert.equal(overview.meta.source, 'fixture');
  assert.equal(overview.data.problems.total, 2);
  assert.equal(overview.data.metrics.load1.state, 'not_collected');
  assert.equal(overview.data.metrics.load1.value, null);
  assert.equal(overview.data.metrics.uptime.state, 'not_collected');
  assert.equal(overview.data.metrics.disk_root_used_pct.state, 'stale');
});

test('CPU ociosa e memória disponível viram "em uso" (100 − valor)', async () => {
  const service = createMonitoringService(createFixtureZabbix(), { hostIds: ['10001'] });
  const { data } = await service.hostMetrics('10001');
  assert.equal(data.metrics.cpu.key, 'system.cpu.util[,idle,avg1]');
  assert.equal(data.metrics.cpu.derived, 'complement');
  assert.ok(Math.abs(data.metrics.cpu.value - 18.4) < 1e-9);
  assert.ok(Math.abs(data.metrics.memory_used_pct.value - 71.2) < 1e-9);
  assert.equal(data.metrics.memory_available.derived, null);
});

test('não inverte de novo quando o pré-processamento do Zabbix já faz 100 − valor', async () => {
  const now = Date.now();
  const clock = String(Math.floor(now / 1000));
  const jaInvertido = [{ type: '21', params: 'return 100 - Number(value);' }];
  const stub = {
    configured: true,
    status: () => ({ state: 'ok' }),
    call: async (/** @type {string} */ method, /** @type {any} */ params) => {
      assert.equal(method, 'item.get');
      assert.deepEqual(params.selectPreprocessing, ['type', 'params']);
      return {
        result: [
          // Itens reais da VPS em 12/12/2026: nomes "CPU utilization" e "Memory utilization".
          { itemid: '72019', key_: 'system.cpu.util[,idle,avg1]', name: 'CPU utilization', lastvalue: '12.07', lastclock: clock, units: '%', value_type: '0', delay: '1m', state: '0', preprocessing: jaInvertido },
          { itemid: '72020', key_: 'vm.memory.size[pavailable]', name: 'Memory utilization', lastvalue: '56.9', lastclock: clock, units: '%', value_type: '0', delay: '1m', state: '0', preprocessing: jaInvertido },
        ],
        meta: { source: 'zabbix', fetchedAt: now, cached: false, stale: false },
      };
    },
  };
  const { data } = await createMonitoringService(stub, { hostIds: ['10821'], now: () => now }).hostMetrics('10821');
  assert.equal(data.metrics.cpu.value, 12.07);
  assert.equal(data.metrics.cpu.derived, null);
  assert.equal(data.metrics.memory_used_pct.value, 56.9);
  assert.equal(data.metrics.memory_used_pct.derived, null);
});

test('chave direta tem prioridade sobre a calculada', async () => {
  const now = Date.now();
  const stub = {
    configured: true,
    status: () => ({ state: 'ok' }),
    call: async () => ({
      result: [
        { itemid: '1', key_: 'system.cpu.util', lastvalue: '30', lastclock: String(Math.floor(now / 1000)), units: '%', value_type: '0', delay: '1m', state: '0' },
        { itemid: '2', key_: 'system.cpu.util[,idle,avg1]', lastvalue: '90', lastclock: String(Math.floor(now / 1000)), units: '%', value_type: '0', delay: '1m', state: '0' },
      ],
      meta: { source: 'zabbix', fetchedAt: now, cached: false, stale: false },
    }),
  };
  const { data } = await createMonitoringService(stub, { hostIds: ['1'], now: () => now }).hostMetrics('1');
  assert.equal(data.metrics.cpu.value, 30);
  assert.equal(data.metrics.cpu.derived, null);
});

test('overview com Zabbix indisponível devolve null e o motivo, nunca zero', async () => {
  const c = createZabbixClient({ url: null, token: null });
  const overview = await createMonitoringService(c, { hostIds: ['10660'] }).overview();
  assert.equal(overview.data.problems, null);
  assert.equal(overview.data.hosts, null);
  assert.equal(overview.data.metrics, null);
  assert.equal(overview.meta.parts.problems.integration, 'not_configured');
});

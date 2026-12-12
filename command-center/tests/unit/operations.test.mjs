import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createOperationsService, judge } from '../../lib/domain/operations.mjs';
import { createFixtureZabbix } from '../../lib/integrations/zabbix/fixture.mjs';

const NOW = 1_800_000_000_000;
const clock = (/** @type {number} */ ageS) => String(NOW / 1000 - ageS);

/** @param {any[]} items */
function stub(items) {
  return {
    configured: true,
    status: () => ({ state: 'ok' }),
    call: async (/** @type {string} */ method, /** @type {any} */ params) => {
      assert.equal(method, 'item.get');
      assert.equal(params.startSearch, true);
      return { result: items, meta: { source: 'zabbix', fetchedAt: NOW, stale: false } };
    },
  };
}
const text = (/** @type {string} */ key, /** @type {string} */ value, ageS = 30) => ({ itemid: key, key_: key, lastvalue: value, lastclock: clock(ageS), units: '', value_type: '1', delay: '0', state: '0' });

test('judge: só julga o serviço quando a coleta está atual', () => {
  assert.equal(judge(undefined, ['ok']), 'not_collected');
  assert.equal(judge(/** @type {any} */ ({ state: 'fresh', value: 'ok' }), ['ok']), 'ok');
  assert.equal(judge(/** @type {any} */ ({ state: 'fresh', value: 'failed' }), ['ok']), 'critical');
  assert.equal(judge(/** @type {any} */ ({ state: 'stale', value: 'failed' }), ['ok']), 'stale');
  assert.equal(judge(/** @type {any} */ ({ state: 'no_data', value: null }), ['ok']), 'no_data');
});

test('contêineres: parado, sem saúde, unhealthy e protótipo LLD ignorado', async () => {
  const service = createOperationsService(stub([
    text('velar.docker.state[a]', 'running'), text('velar.docker.health[a]', 'unhealthy'),
    text('velar.docker.state[b]', 'exited'), text('velar.docker.health[b]', 'not reported'),
    text('velar.docker.state[c]', 'running'), text('velar.docker.health[c]', 'not reported'),
    { ...text('velar.docker.state[{#CONTAINER}]', ''), lastclock: '0' },
  ]), { now: () => NOW });
  const { data } = await service.snapshot('1');
  assert.deepEqual(data.docker.containers.map((/** @type {any} */ c) => [c.name, c.status]), [['a', 'critical'], ['b', 'stopped'], ['c', 'ok']]);
  assert.equal(data.docker.totals.total, null, 'total ausente fica null, não 0');
});

test('item dependente usa o intervalo do mestre: Docker atrasa após 3 min, backup após 15 min', async () => {
  const service = createOperationsService(stub([
    text('velar.docker.state[a]', 'running', 200),
    text('velar.backup.local.status', 'ok', 600),
    text('velar.backup.b2.status', 'ok', 1000),
  ]), { now: () => NOW });
  const { data } = await service.snapshot('1');
  assert.equal(data.docker.containers[0].status, 'stale');
  assert.equal(data.backups.local.status, 'ok');
  assert.equal(data.backups.b2.status, 'stale');
});

test('backup com falha e agente Wazuh desconectado viram crítico', async () => {
  const service = createOperationsService(stub([
    text('velar.backup.local.status', 'failed'),
    { ...text('velar.backup.local.last_success', String(NOW / 1000 - 90_000)), value_type: '3' },
    text('velar.wazuh.status', 'disconnected'), text('velar.wazuh.service', 'active'),
    { ...text('systemd.unit.info[fail2ban.service,ActiveState]', 'inactive'), delay: '1m' },
    { ...text('systemd.unit.info[velar-b2-upload.service,Result,Service]', 'exit-code'), delay: '1m' },
  ]), { now: () => NOW });
  const { data } = await service.snapshot('1');
  assert.equal(data.backups.local.status, 'critical');
  assert.equal(data.backups.local.last_success, NOW - 90_000_000);
  assert.equal(data.security.wazuh_agent.status, 'critical');
  assert.equal(data.security.controls.find((/** @type {any} */ c) => c.unit === 'fail2ban.service').status, 'critical');
  assert.equal(data.security.controls.find((/** @type {any} */ c) => c.unit === 'ssh.socket').status, 'not_collected');
  assert.equal(data.services.find((/** @type {any} */ s) => s.unit === 'velar-b2-upload.service').status, 'critical');
  assert.equal(data.backups.integrity_check.status, 'not_collected');
});

test('restic check do B2: ok, falha e atraso vêm dos itens velar.backup.b2_check.*', async () => {
  const num = (/** @type {string} */ key, /** @type {number} */ value) => ({ ...text(key, String(value)), value_type: '3' });
  const run = async (/** @type {string} */ status, /** @type {number} */ age) => (await createOperationsService(stub([
    text('velar.backup.b2_check.status', status),
    num('velar.backup.b2_check.last_success', NOW / 1000 - age),
    num('velar.backup.b2_check.age_seconds', age),
  ]), { now: () => NOW }).snapshot('1')).data.backups.integrity_check;
  const ok = await run('ok', 3 * 86400);
  assert.equal(ok.status, 'ok');
  assert.equal(ok.last_success, NOW - 3 * 86400 * 1000);
  assert.match(ok.reason, /há 3 dias/);
  assert.equal((await run('failed', 9 * 86400)).status, 'critical');
  assert.match((await run('stale', 9 * 86400)).reason, /Mais de 8 dias/);
});

test('fixture: dados de teste marcados como tal', async () => {
  const result = await createOperationsService(createFixtureZabbix()).snapshot('10001');
  assert.equal(result.meta.source, 'fixture');
  assert.equal(result.data.docker.containers.length, 4);
  assert.equal(result.data.backups.b2.status, 'stale');
});

// Fonte de DADOS DE TESTE para desenvolvimento local. Nunca habilitada em produção
// (validateConfig recusa). Toda resposta sai marcada como source: "fixture".

/**
 * @param {{ now?: () => number }} [options]
 */
export function createFixtureZabbix(options = {}) {
  const now = options.now || Date.now;
  const clock = (/** @type {number} */ agoS) => String(Math.floor(now() / 1000) - agoS);
  /** @type {Record<string, (params: any) => unknown>} */
  const data = {
    'apiinfo.version': () => '8.0.0',
    'host.get': params => params.countOutput ? '2' : [
      { hostid: '10001', host: 'fixture-vps', name: 'VPS de teste', status: '0', active_available: '1' },
      { hostid: '10002', host: 'fixture-site', name: 'Site público de teste', status: '0', active_available: '0' },
    ],
    'item.get': params => params.search ? operationItems() : [
      // Mesmas chaves do host VELAR VPS no inventário de 12/12/2026 (sem uptime e sem load).
      { itemid: '1', key_: 'system.cpu.util[,idle,avg1]', name: 'CPU idle', lastvalue: '81.6', lastclock: clock(20), units: '%', value_type: '0', delay: '1m', state: '0' },
      { itemid: '2', key_: 'vm.memory.size[pavailable]', name: 'Available memory %', lastvalue: '28.8', lastclock: clock(20), units: '%', value_type: '0', delay: '1m', state: '0' },
      { itemid: '3', key_: 'vm.memory.size[available]', name: 'Available memory', lastvalue: '594000000', lastclock: clock(20), units: 'B', value_type: '3', delay: '1m', state: '0' },
      { itemid: '4', key_: 'vfs.fs.size[/,pused]', name: 'Root: used %', lastvalue: '34.9', lastclock: clock(400), units: '%', value_type: '0', delay: '1m', state: '0' },
    ],
    'problem.get': () => [
      { eventid: '9001', objectid: '501', name: '[TESTE] Uso de disco acima de 80%', severity: '2', clock: clock(5400), acknowledged: '0', suppressed: '0', tags: [{ tag: 'component', value: 'storage' }] },
      { eventid: '9002', objectid: '502', name: '[TESTE] Agente Wazuh sem conexão com a central', severity: '4', clock: clock(780), acknowledged: '1', suppressed: '0', tags: [{ tag: 'component', value: 'wazuh' }] },
    ],
    'trigger.get': () => [
      { triggerid: '501', hosts: [{ hostid: '10001', name: 'VPS de teste' }] },
      { triggerid: '502', hosts: [{ hostid: '10001', name: 'VPS de teste' }] },
    ],
  };

  // Itens de Docker, systemd, backup e Wazuh com o mesmo formato do coletor real.
  // Um contêiner parado, um sem healthcheck e o backup B2 desatualizado exercitam os estados.
  function operationItems() {
    const text = (/** @type {string} */ key, /** @type {string} */ value, /** @type {number} */ age = 30) => ({ itemid: key, key_: key, name: key, lastvalue: value, lastclock: clock(age), units: '', value_type: '1', delay: '0', state: '0' });
    const num = (/** @type {string} */ key, /** @type {number} */ value, /** @type {string} */ units = '', /** @type {number} */ age = 30) => ({ itemid: key, key_: key, name: key, lastvalue: String(value), lastclock: clock(age), units, value_type: '3', delay: '0', state: '0' });
    const nowS = Math.floor(now() / 1000);
    const containers = [['teste-proxy', 'running', 'not reported'], ['teste-banco', 'running', 'healthy'], ['teste-zabbix-db', 'running', 'healthy'], ['teste-antigo', 'exited', 'not reported']];
    return [
      num('velar.docker.total', containers.length), num('velar.docker.running', 3), num('velar.docker.unhealthy', 0), num('velar.docker.collected_at', nowS - 30, 'unixtime'),
      ...containers.flatMap(([name, state, health]) => [text(`velar.docker.state[${name}]`, state), text(`velar.docker.health[${name}]`, health)]),
      { ...text('velar.docker.state[{#CONTAINER}]', ''), lastclock: '0' },
      ...['docker.service', 'fail2ban.service', 'ssh.socket', 'velar-firewall.service', 'wazuh-agent.service', 'zabbix-agent2.service'].map(unit => ({ ...text(`systemd.unit.info[${unit},ActiveState]`, 'active', 20), delay: '1m' })),
      { ...text('systemd.unit.info[velar-backup-local.service,Result,Service]', 'success', 20), delay: '1m' },
      text('velar.backup.local.status', 'ok', 60), num('velar.backup.local.last_success', nowS - 900, 'unixtime', 60), num('velar.backup.local.age_seconds', 900, 's', 60),
      text('velar.backup.b2.status', 'ok', 1200), num('velar.backup.b2.last_success', nowS - 84_000, 'unixtime', 1200), num('velar.backup.b2.age_seconds', 84_000, 's', 1200),
      text('velar.backup.zabbix.status', 'ok', 60),
      text('velar.wazuh.status', 'connected', 20), text('velar.wazuh.service', 'active', 20), { ...num('velar.wazuh.last_ack_age', 7, '', 20), value_type: '0' },
    ];
  }

  return {
    configured: true,
    fixture: true,
    /** @param {string} method @param {object} [params] */
    async call(method, params = {}) {
      const handler = data[method];
      if (!handler) return { result: [], meta: { source: 'fixture', fetchedAt: now(), cached: false, stale: false } };
      return { result: handler(params), meta: { source: 'fixture', fetchedAt: now(), cached: false, stale: false } };
    },
    status: () => ({ state: 'fixture', breaker: 'closed', lastSuccessAt: now(), lastErrorAt: null, lastError: null, consecutiveFailures: 0 }),
    cacheSize: () => 0,
  };
}

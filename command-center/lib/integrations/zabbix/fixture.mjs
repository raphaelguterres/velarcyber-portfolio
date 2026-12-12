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
    'item.get': () => [
      { itemid: '1', key_: 'system.cpu.util', name: 'CPU utilization', lastvalue: '18.4', lastclock: clock(20), units: '%', value_type: '0', delay: '1m', state: '0' },
      { itemid: '2', key_: 'vm.memory.utilization', name: 'Memory utilization', lastvalue: '71.2', lastclock: clock(20), units: '%', value_type: '0', delay: '1m', state: '0' },
      { itemid: '3', key_: 'vm.memory.size[available]', name: 'Available memory', lastvalue: '594000000', lastclock: clock(20), units: 'B', value_type: '3', delay: '1m', state: '0' },
      { itemid: '4', key_: 'vfs.fs.size[/,pused]', name: 'Root: used %', lastvalue: '34.9', lastclock: clock(400), units: '%', value_type: '0', delay: '1m', state: '0' },
      { itemid: '5', key_: 'system.uptime', name: 'System uptime', lastvalue: '604800', lastclock: clock(30), units: 'uptime', value_type: '3', delay: '1m', state: '0' },
      { itemid: '6', key_: 'system.cpu.load[all,avg1]', name: 'Load average (1m)', lastvalue: '', lastclock: '0', units: '', value_type: '0', delay: '1m', state: '0' },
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

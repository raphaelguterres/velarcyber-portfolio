// Serviços de domínio: combinam chamadas ao Zabbix e devolvem envelopes { data, meta }.
// Falha de integração é reportada como tal, nunca como falha da infraestrutura.

import { ZabbixError } from '../integrations/zabbix/client.mjs';
import { countBySeverity, normalizeHost, normalizeItem, normalizeProblems } from '../integrations/zabbix/normalize.mjs';

// Chaves candidatas, na ordem de preferência. A primeira encontrada vence.
// `complement: true` converte uma porcentagem livre/ociosa em "em uso" (100 − valor).
// Inventário do host VELAR VPS em 12/12/2026: existem system.cpu.util[,idle,avg1],
// vm.memory.size[pavailable], vm.memory.size[available] e vfs.fs.size[/,pused];
// não existem system.uptime nem system.cpu.load (aparecem como "não coletado").
/** @typedef {{ key: string, complement?: boolean }} MetricSource */
/** @type {Readonly<Record<string, MetricSource[]>>} */
export const METRIC_KEYS = Object.freeze({
  cpu: [{ key: 'system.cpu.util' }, { key: 'system.cpu.util[,idle,avg1]', complement: true }],
  load1: [{ key: 'system.cpu.load[all,avg1]' }],
  memory_used_pct: [{ key: 'vm.memory.utilization' }, { key: 'vm.memory.size[pavailable]', complement: true }],
  memory_available: [{ key: 'vm.memory.size[available]' }],
  disk_root_used_pct: [{ key: 'vfs.fs.dependent.size[/,pused]' }, { key: 'vfs.fs.size[/,pused]' }],
  uptime: [{ key: 'system.uptime' }],
});

// Um passo JavaScript "return 100 - value" no próprio item significa que o Zabbix já entrega
// a porcentagem em uso. Na VPS, system.cpu.util[,idle,avg1] e vm.memory.size[pavailable] têm esse
// passo (itens "CPU utilization" e "Memory utilization"); inverter de novo mostraria o ocioso/livre.
const ALREADY_COMPLEMENTED = /return\s+100\s*-\s*(Number\s*\(\s*value\s*\)|parseFloat\s*\(\s*value\s*\)|value)\s*;?\s*$/;

/**
 * @param {any} item item bruto do item.get, com `preprocessing` quando pedido
 * @returns {boolean}
 */
export function zabbixAlreadyComplements(item) {
  return Array.isArray(item?.preprocessing) && item.preprocessing.some((/** @type {any} */ step) =>
    String(step?.type) === '21' && ALREADY_COMPLEMENTED.test(String(step?.params || '').trim()));
}

/**
 * @param {import('../integrations/zabbix/normalize.mjs').MetricValue} metric
 * @param {MetricSource} source
 * @param {any} [item] item bruto, para detectar inversão já feita pelo Zabbix
 */
function applySource(metric, source, item) {
  const complement = !!source.complement && !zabbixAlreadyComplements(item);
  if (!complement || typeof metric.value !== 'number') return { ...metric, derived: complement ? 'complement' : null };
  return { ...metric, value: Math.min(100, Math.max(0, 100 - metric.value)), derived: 'complement' };
}

/**
 * @typedef {{ call: (method: string, params?: object, options?: { ttlMs?: number }) => Promise<{ result: any, meta: any }>,
 *   status: () => any, configured: boolean, fixture?: boolean }} ZabbixLike
 */

/**
 * @param {Array<{ source: string, fetchedAt: number, stale: boolean }>} metas
 * @param {ZabbixLike} zabbix
 */
function combineMeta(metas, zabbix) {
  const source = metas.some(meta => meta.source === 'fixture') ? 'fixture' : 'zabbix';
  const stale = metas.some(meta => meta.stale);
  const status = zabbix.status();
  return {
    source,
    fetched_at: metas.length ? Math.min(...metas.map(meta => meta.fetchedAt)) : null,
    freshness: stale ? 'stale' : 'fresh',
    integration: status.state,
  };
}

/**
 * @param {unknown} error
 * @param {ZabbixLike} zabbix
 */
export function unavailableMeta(error, zabbix) {
  const kind = error instanceof ZabbixError ? error.kind : 'unexpected';
  return {
    source: 'zabbix',
    fetched_at: null,
    freshness: 'expired',
    integration: kind === 'not_configured' ? 'not_configured' : kind === 'auth' ? 'auth_error' : zabbix.status().state,
    error: kind,
  };
}

/**
 * @param {ZabbixLike} zabbix
 * @param {{ hostIds: string[], now?: () => number }} options
 */
export function createMonitoringService(zabbix, { hostIds, now = Date.now }) {
  const scope = hostIds.length ? { hostids: hostIds } : {};

  async function problems() {
    const problemCall = await zabbix.call('problem.get', {
      ...scope,
      output: ['eventid', 'objectid', 'name', 'severity', 'clock', 'acknowledged', 'suppressed'],
      selectTags: ['tag', 'value'],
      source: 0,
      object: 0,
      recent: false,
      sortfield: ['eventid'],
      sortorder: 'DESC',
      limit: 200,
    }, { ttlMs: 30_000 });
    const list = Array.isArray(problemCall.result) ? problemCall.result : [];
    const triggerIds = [...new Set(list.map((/** @type {any} */ problem) => String(problem.objectid)).filter(id => /^\d+$/.test(id)))];
    const metas = [problemCall.meta];
    /** @type {Map<string, {id: string, name: string}[]>} */
    const hostsByTrigger = new Map();
    if (triggerIds.length) {
      const triggerCall = await zabbix.call('trigger.get', {
        triggerids: triggerIds,
        output: ['triggerid'],
        selectHosts: ['hostid', 'name'],
      }, { ttlMs: 300_000 });
      metas.push(triggerCall.meta);
      for (const trigger of Array.isArray(triggerCall.result) ? triggerCall.result : []) {
        hostsByTrigger.set(String(trigger.triggerid), (trigger.hosts || []).map((/** @type {any} */ host) => ({ id: String(host.hostid), name: String(host.name) })));
      }
    }
    const items = normalizeProblems(list, hostsByTrigger, now());
    return { data: { items, counts: countBySeverity(items), limited: list.length >= 200 }, meta: combineMeta(metas, zabbix) };
  }

  async function hosts() {
    const call = await zabbix.call('host.get', {
      ...scope,
      output: ['hostid', 'host', 'name', 'status', 'active_available'],
      sortfield: 'name',
    }, { ttlMs: 600_000 });
    return { data: { items: (Array.isArray(call.result) ? call.result : []).map(normalizeHost) }, meta: combineMeta([call.meta], zabbix) };
  }

  /** @param {string} hostId */
  async function hostMetrics(hostId) {
    const keys = Object.values(METRIC_KEYS).flat().map(source => source.key);
    const call = await zabbix.call('item.get', {
      hostids: [hostId],
      filter: { key_: keys },
      output: ['itemid', 'key_', 'name', 'lastvalue', 'lastclock', 'units', 'value_type', 'delay', 'state', 'error'],
      selectPreprocessing: ['type', 'params'],
    }, { ttlMs: 60_000 });
    const byKey = new Map((Array.isArray(call.result) ? call.result : []).map((/** @type {any} */ item) => [item.key_, item]));
    const at = now();
    /** @type {Record<string, unknown>} */
    const metrics = {};
    for (const [name, candidates] of Object.entries(METRIC_KEYS)) {
      const source = candidates.find(candidate => byKey.has(candidate.key));
      metrics[name] = source
        ? applySource(normalizeItem(byKey.get(source.key), at), source, byKey.get(source.key))
        : { key: candidates[0].key, name, value: null, units: '', state: 'not_collected', last_clock: null, age_s: null, item_id: '', error: null, derived: null };
    }
    return { data: { host_id: hostId, metrics }, meta: combineMeta([call.meta], zabbix) };
  }

  async function overview() {
    const [hostResult, problemResult] = await Promise.allSettled([hosts(), problems()]);
    const primary = hostIds[0] || (hostResult.status === 'fulfilled' ? hostResult.value.data.items[0]?.id : undefined);
    const metricResult = primary ? await hostMetrics(primary).then(
      value => ({ status: 'fulfilled', value }),
      reason => ({ status: 'rejected', reason }),
    ) : null;
    const part = (/** @type {any} */ result) => result?.status === 'fulfilled'
      ? result.value
      : { data: null, meta: unavailableMeta(result?.reason, zabbix) };
    const hostPart = part(hostResult);
    const problemPart = part(problemResult);
    const metricPart = metricResult ? part(metricResult) : { data: null, meta: { source: 'zabbix', integration: zabbix.status().state, error: 'no_host' } };
    const hostItems = hostPart.data?.items || null;
    return {
      data: {
        hosts: hostItems === null ? null : {
          total: hostItems.length,
          unavailable: hostItems.filter((/** @type {any} */ host) => host.agent === 'unavailable').length,
        },
        problems: problemPart.data ? { counts: problemPart.data.counts, total: problemPart.data.items.length, top: problemPart.data.items.slice(0, 5) } : null,
        primary_host: primary ? { id: primary, name: hostItems?.find((/** @type {any} */ host) => host.id === primary)?.name ?? null } : null,
        metrics: metricPart.data?.metrics ?? null,
      },
      meta: {
        parts: { hosts: hostPart.meta, problems: problemPart.meta, metrics: metricPart.meta },
        integration: zabbix.status().state,
        source: zabbix.fixture ? 'fixture' : 'zabbix',
        generated_at: now(),
      },
    };
  }

  return { problems, hosts, hostMetrics, overview };
}

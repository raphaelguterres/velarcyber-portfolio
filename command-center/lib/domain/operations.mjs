// Docker, serviços systemd, backups e agente Wazuh a partir dos itens que o host VELAR VPS
// já coleta no Zabbix (inventário de 12/12/2026). Somente leitura: um item.get por consulta.
//
// Nenhum limite é inventado aqui. O estado vem do valor que o próprio coletor publica
// ("ok", "running", "connected", "active", "success"); idade e horários são mostrados como estão.

import { normalizeItem } from '../integrations/zabbix/normalize.mjs';

/**
 * Intervalo esperado por grupo. Itens dependentes têm delay 0 no Zabbix, então o frescor
 * usa o intervalo do item mestre: Docker e Wazuh a cada 1 min, backups a cada 5 min.
 */
export const EXPECTED_INTERVAL_MS = Object.freeze({
  docker: 60_000,
  wazuh: 60_000,
  backup: 300_000,
});

const PREFIXES = ['velar.docker.', 'velar.backup.', 'velar.wazuh.', 'systemd.unit.info['];
const OUTPUT = ['itemid', 'key_', 'name', 'lastvalue', 'lastclock', 'units', 'value_type', 'delay', 'state', 'error'];

/**
 * Estado operacional de um valor textual: só é "ok" ou "critical" quando a coleta está atual.
 * Coleta atrasada, ausente ou não suportada aparece como tal, nunca como falha do serviço.
 * @param {import('../integrations/zabbix/normalize.mjs').MetricValue|undefined} metric
 * @param {string[]} okValues
 */
export function judge(metric, okValues) {
  if (!metric) return 'not_collected';
  if (metric.state !== 'fresh') return metric.state;
  return okValues.includes(String(metric.value)) ? 'ok' : 'critical';
}

/** @param {string} key */
const argument = key => {
  const match = key.match(/\[(.*)\]$/);
  return match ? match[1] : '';
};

/**
 * @param {import('./monitoring.mjs').ZabbixLike} zabbix
 * @param {{ now?: () => number }} [options]
 */
export function createOperationsService(zabbix, { now = Date.now } = {}) {
  /** @param {string} hostId */
  async function snapshot(hostId) {
    const call = await zabbix.call('item.get', {
      hostids: [hostId],
      search: { key_: PREFIXES },
      searchByAny: true,
      startSearch: true,
      output: OUTPUT,
    }, { ttlMs: 60_000 });
    const at = now();
    const raw = Array.isArray(call.result) ? call.result : [];
    /** @type {Map<string, import('../integrations/zabbix/normalize.mjs').MetricValue>} */
    const byKey = new Map();
    for (const item of raw) {
      const key = String(item.key_ || '');
      if (key.includes('{#')) continue; // protótipo de descoberta, sem valor próprio
      const group = key.startsWith('velar.docker.') ? 'docker' : key.startsWith('velar.wazuh.') ? 'wazuh' : key.startsWith('velar.backup.') ? 'backup' : null;
      byKey.set(key, normalizeItem(item, at, group ? { intervalMs: EXPECTED_INTERVAL_MS[group] } : {}));
    }
    const meta = call.meta || {};
    return {
      data: { host_id: hostId, ...build(byKey) },
      meta: { source: meta.source === 'fixture' ? 'fixture' : 'zabbix', fetched_at: meta.fetchedAt ?? null, freshness: meta.stale ? 'stale' : 'fresh', integration: zabbix.status().state },
    };
  }

  /** @param {Map<string, import('../integrations/zabbix/normalize.mjs').MetricValue>} byKey */
  function build(byKey) {
    const get = (/** @type {string} */ key) => byKey.get(key);

    /** @type {Map<string, { name: string, state: any, health: any }>} */
    const containers = new Map();
    for (const [key, metric] of byKey) {
      const kind = key.startsWith('velar.docker.state[') ? 'state' : key.startsWith('velar.docker.health[') ? 'health' : null;
      if (!kind) continue;
      const name = argument(key).slice(0, 128);
      const entry = containers.get(name) || { name, state: undefined, health: undefined };
      entry[kind] = metric;
      containers.set(name, entry);
    }
    const containerList = [...containers.values()].map(entry => {
      const running = judge(entry.state, ['running']);
      const health = entry.health?.state === 'fresh' ? String(entry.health.value) : null;
      let status = running;
      if (running === 'critical') status = 'stopped';
      else if (running === 'ok' && health === 'unhealthy') status = 'critical';
      else if (running === 'ok' && health === 'starting') status = 'warning';
      return {
        name: entry.name,
        status,
        state: entry.state?.value ?? null,
        health,
        collected_at: entry.state?.last_clock ?? null,
        freshness: entry.state?.state ?? 'not_collected',
      };
    }).sort((a, b) => order(a.status) - order(b.status) || a.name.localeCompare(b.name));

    const services = [...byKey.entries()]
      .filter(([key]) => key.startsWith('systemd.unit.info['))
      .map(([key, metric]) => {
        const [unit, property] = argument(key).split(',');
        const isResult = property === 'Result';
        return {
          unit: unit.slice(0, 128),
          property: isResult ? 'Result' : 'ActiveState',
          value: metric.value,
          status: judge(metric, isResult ? ['success'] : ['active']),
          collected_at: metric.last_clock,
          freshness: metric.state,
          key,
        };
      })
      .sort((a, b) => order(a.status) - order(b.status) || a.unit.localeCompare(b.unit));

    const backup = (/** @type {string} */ name) => ({
      status: judge(get(`velar.backup.${name}.status`), ['ok']),
      reported: get(`velar.backup.${name}.status`)?.value ?? null,
      last_success: numeric(get(`velar.backup.${name}.last_success`)) === null ? null : /** @type {number} */ (numeric(get(`velar.backup.${name}.last_success`))) * 1000,
      age_s: numeric(get(`velar.backup.${name}.age_seconds`)),
      collected_at: get(`velar.backup.${name}.status`)?.last_clock ?? null,
      freshness: get(`velar.backup.${name}.status`)?.state ?? 'not_collected',
    });

    const unit = (/** @type {string} */ name) => services.find(service => service.unit === name && service.property === 'ActiveState') || null;
    const wazuhStatus = get('velar.wazuh.status');
    const wazuhService = get('velar.wazuh.service');
    const wazuhJudged = [judge(wazuhService, ['active']), judge(wazuhStatus, ['connected'])];

    return {
      docker: {
        totals: {
          total: numeric(get('velar.docker.total')),
          running: numeric(get('velar.docker.running')),
          unhealthy: numeric(get('velar.docker.unhealthy')),
          collected_at: numeric(get('velar.docker.collected_at')) === null ? null : /** @type {number} */ (numeric(get('velar.docker.collected_at'))) * 1000,
          freshness: get('velar.docker.total')?.state ?? 'not_collected',
        },
        containers: containerList,
        measured: ['estado', 'saúde (healthcheck)'],
        not_collected: ['CPU', 'memória', 'reinicializações', 'portas publicadas'],
      },
      services,
      backups: {
        local: backup('local'),
        b2: backup('b2'),
        zabbix: {
          status: judge(get('velar.backup.zabbix.status'), ['ok']),
          reported: get('velar.backup.zabbix.status')?.value ?? null,
          collected_at: get('velar.backup.zabbix.status')?.last_clock ?? null,
          freshness: get('velar.backup.zabbix.status')?.state ?? 'not_collected',
        },
        integrity_check: integrity(backup('b2_check'), get('velar.backup.b2_check.status') !== undefined),
        restore_test: { status: 'not_collected', reason: 'O último teste de restauração não é publicado no Zabbix.' },
      },
      security: {
        wazuh_agent: {
          status: wazuhJudged.includes('critical') ? 'critical' : wazuhJudged.every(state => state === 'ok') ? 'ok' : wazuhJudged.find(state => state !== 'ok') || 'not_collected',
          connection: wazuhStatus?.value ?? null,
          service: wazuhService?.value ?? null,
          last_ack_age_s: numeric(get('velar.wazuh.last_ack_age')),
          collected_at: wazuhStatus?.last_clock ?? null,
          freshness: wazuhStatus?.state ?? 'not_collected',
        },
        controls: ['ssh.socket', 'fail2ban.service', 'velar-firewall.service', 'wazuh-agent.service'].map(name => ({ unit: name, ...(unit(name) || { status: 'not_collected', value: null, collected_at: null }) })),
        not_connected: ['Alertas do Wazuh (exige a API da central)', 'Falhas de SSH e bloqueios do fail2ban', 'Integridade de arquivos (FIM) e uso de sudo'],
      },
    };
  }

  return { snapshot };
}

/**
 * Linha do restic check semanal (velar-b2-check na VPS, itens velar.backup.b2_check.*).
 * @param {ReturnType<any>} check resultado de backup('b2_check')
 * @param {boolean} collected se o item de status existe no Zabbix
 */
function integrity(check, collected) {
  if (!collected) {
    return { status: 'not_collected', reason: 'Nenhuma verificação agendada de integridade do repositório (restic check) foi encontrada na VPS.' };
  }
  const days = check.age_s === null ? null : Math.floor(check.age_s / 86400);
  const when = days === null ? 'sem sucesso registrado' : days === 0 ? 'último sucesso hoje' : `último sucesso há ${days} dia${days > 1 ? 's' : ''}`;
  const detail = {
    ok: `Sem erros; ${when}. Amostra de 5% dos dados, toda quarta às 05:30.`,
    failed: `A última execução falhou; ${when}. Ver journalctl -u velar-b2-check.`,
    stale: `Mais de 8 dias sem verificação bem-sucedida; ${when}.`,
    unknown: 'A verificação ainda não rodou.',
  }[String(check.reported)] || `Estado informado: ${check.reported ?? 'sem valor'}; ${when}.`;
  return { ...check, reason: check.freshness === 'fresh' ? detail : `Coleta ${check.freshness}. ${detail}` };
}

const ORDER = { critical: 0, unsupported: 1, stale: 2, no_data: 3, not_collected: 4, warning: 5, stopped: 6, ok: 7 };
/** @param {string} status */
const order = status => ORDER[/** @type {keyof typeof ORDER} */ (status)] ?? 4;

/** @param {import('../integrations/zabbix/normalize.mjs').MetricValue|undefined} metric */
function numeric(metric) {
  if (!metric || metric.value === null) return null;
  const value = Number(metric.value);
  return Number.isFinite(value) ? value : null;
}

// Converte respostas do Zabbix em contratos internos. Ausência nunca vira zero.

export const SEVERITIES = /** @type {const} */ (['not_classified', 'information', 'warning', 'average', 'high', 'disaster']);

/** @param {unknown} value */
export function severityName(value) {
  const level = Number(value);
  return Number.isInteger(level) && level >= 0 && level <= 5 ? SEVERITIES[level] : 'not_classified';
}

/** @param {unknown} value */
const digits = value => typeof value === 'string' && /^\d{1,20}$/.test(value);

/** @param {unknown} clock @returns {number|null} */
export function clockMs(clock) {
  const n = Number(clock);
  return Number.isFinite(n) && n > 0 ? n * 1000 : null;
}

/**
 * Converte o intervalo de coleta do Zabbix ("30s", "1m", "1h", "60") em ms.
 * Macros ou formatos agendados retornam null.
 * @param {unknown} delay
 */
export function delayMs(delay) {
  const match = typeof delay === 'string' && delay.trim().match(/^(\d+)([smhdw]?)$/);
  if (!match) return null;
  const unit = { '': 1, s: 1, m: 60, h: 3600, d: 86_400, w: 604_800 }[match[2]] ?? 1;
  const ms = Number(match[1]) * unit * 1000;
  return ms > 0 ? ms : null;
}

/**
 * @typedef {'fresh'|'stale'|'no_data'|'unsupported'} ValueState
 * @typedef {{ key: string, name: string, value: number|string|null, units: string, state: ValueState,
 *   last_clock: number|null, age_s: number|null, item_id: string, error: string|null }} MetricValue
 */

/**
 * @param {any} item
 * @param {number} now
 * @param {{ intervalMs?: number }} [options] intervalo esperado; necessário para itens dependentes (delay 0)
 * @returns {MetricValue}
 */
export function normalizeItem(item, now, options = {}) {
  const last = clockMs(item.lastclock);
  const interval = options.intervalMs ?? delayMs(item.delay) ?? 60_000;
  const numeric = ['0', '3'].includes(String(item.value_type));
  const raw = item.lastvalue;
  const parsed = last === null || raw === undefined || raw === '' ? null : numeric ? Number(raw) : String(raw);
  /** @type {ValueState} */
  let state;
  if (String(item.state) === '1') state = 'unsupported';
  else if (last === null || parsed === null || (typeof parsed === 'number' && !Number.isFinite(parsed))) state = 'no_data';
  else if (now - last > interval * 3) state = 'stale';
  else state = 'fresh';
  return {
    key: String(item.key_ || ''),
    name: String(item.name || item.key_ || ''),
    value: state === 'no_data' || state === 'unsupported' ? null : parsed,
    units: String(item.units || ''),
    state,
    last_clock: last,
    age_s: last === null ? null : Math.max(0, Math.round((now - last) / 1000)),
    item_id: String(item.itemid || ''),
    error: state === 'unsupported' && item.error ? String(item.error).slice(0, 200) : null,
  };
}

/**
 * @param {any[]} problems resultado de problem.get
 * @param {Map<string, {id: string, name: string}[]>} hostsByTrigger
 * @param {number} now
 */
export function normalizeProblems(problems, hostsByTrigger, now) {
  if (!Array.isArray(problems)) throw new Error('problem.get sem lista');
  return problems
    .filter(problem => digits(problem.eventid) && digits(problem.objectid))
    .map(problem => {
      const started = clockMs(problem.clock);
      return {
        id: problem.eventid,
        trigger_id: problem.objectid,
        name: String(problem.name || '').slice(0, 300),
        severity: severityName(problem.severity),
        severity_level: Number(problem.severity) || 0,
        hosts: hostsByTrigger.get(problem.objectid) || [],
        started_at: started,
        duration_s: started === null ? null : Math.max(0, Math.round((now - started) / 1000)),
        acknowledged: String(problem.acknowledged) === '1',
        suppressed: String(problem.suppressed) === '1',
        origin: 'zabbix',
        tags: Array.isArray(problem.tags)
          ? problem.tags.slice(0, 20).map((/** @type {any} */ tag) => ({ tag: String(tag.tag).slice(0, 64), value: String(tag.value ?? '').slice(0, 128) }))
          : [],
      };
    })
    .sort((a, b) => b.severity_level - a.severity_level || (b.started_at ?? 0) - (a.started_at ?? 0));
}

/** @param {{ severity_level: number }[]} problems */
export function countBySeverity(problems) {
  const counts = Object.fromEntries(SEVERITIES.map(name => [name, 0]));
  for (const problem of problems) counts[SEVERITIES[problem.severity_level] || 'not_classified'] += 1;
  return counts;
}

/**
 * @param {any} host
 */
export function normalizeHost(host) {
  const availability = { 0: 'unknown', 1: 'available', 2: 'unavailable' }[Number(host.active_available)] || 'unknown';
  return {
    id: String(host.hostid),
    host: String(host.host || ''),
    name: String(host.name || host.host || ''),
    monitored: String(host.status) === '0',
    agent: availability,
  };
}

// Formatação em pt-BR, fuso de São Paulo. Valores ausentes viram "—", nunca 0.

const TZ = 'America/Sao_Paulo';
const timeFormat = new Intl.DateTimeFormat('pt-BR', { timeZone: TZ, hour: '2-digit', minute: '2-digit', second: '2-digit' });
const dateTimeFormat = new Intl.DateTimeFormat('pt-BR', { timeZone: TZ, day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' });

/** @param {number|null|undefined} ms */
export const time = ms => (ms ? timeFormat.format(ms) : '—');
/** @param {number|null|undefined} ms */
export const dateTime = ms => (ms ? dateTimeFormat.format(ms) : '—');

/** @param {number|null|undefined} seconds */
export function duration(seconds) {
  if (seconds === null || seconds === undefined || !Number.isFinite(seconds)) return '—';
  const s = Math.max(0, Math.round(seconds));
  const d = Math.floor(s / 86_400);
  const hh = Math.floor((s % 86_400) / 3600);
  const mm = Math.floor((s % 3600) / 60);
  if (d) return `${d}d ${hh}h`;
  if (hh) return `${hh}h ${mm}min`;
  if (mm) return `${mm}min`;
  return `${s}s`;
}

/** @param {number|null|undefined} ms @param {number} [now] */
export function ago(ms, now = Date.now()) {
  if (!ms) return 'sem leitura';
  const s = Math.round((now - ms) / 1000);
  if (s < 5) return 'agora';
  return `há ${duration(s)}`;
}

/** @param {number} bytes */
function bytes(bytes) {
  const units = ['B', 'KiB', 'MiB', 'GiB', 'TiB'];
  let value = bytes;
  let unit = 0;
  while (Math.abs(value) >= 1024 && unit < units.length - 1) {
    value /= 1024;
    unit += 1;
  }
  return `${value.toFixed(value >= 100 || unit === 0 ? 0 : 1)} ${units[unit]}`;
}

/**
 * @param {{ value: number|string|null, units: string }} metric
 * @returns {{ value: string, unit: string }}
 */
export function metricValue(metric) {
  if (!metric || metric.value === null || metric.value === undefined) return { value: '—', unit: '' };
  if (typeof metric.value !== 'number') return { value: String(metric.value), unit: '' };
  if (metric.units === 'B') {
    const [value, unit] = bytes(metric.value).split(' ');
    return { value, unit };
  }
  if (metric.units === 'uptime' || metric.units === 's') return { value: duration(metric.value), unit: '' };
  if (metric.units === '%') return { value: metric.value.toFixed(1), unit: '%' };
  return { value: Number.isInteger(metric.value) ? String(metric.value) : metric.value.toFixed(2), unit: metric.units };
}

export const SEVERITY_LABEL = {
  not_classified: 'Não classificada',
  information: 'Informação',
  warning: 'Aviso',
  average: 'Média',
  high: 'Alta',
  disaster: 'Desastre',
};

export const STATE_LABEL = {
  ok: 'Normal',
  warning: 'Atenção',
  critical: 'Crítico',
  info: 'Informação',
  fresh: 'Atual',
  stale: 'Desatualizado',
  no_data: 'Sem dados',
  not_collected: 'Não coletado',
  unsupported: 'Não suportado',
  degraded: 'Degradado',
  unavailable: 'Indisponível',
  auth_error: 'Erro de autenticação',
  not_configured: 'Não configurado',
  fixture: 'Dados de teste',
  available: 'Disponível',
  unknown: 'Desconhecido',
  stopped: 'Parado',
};

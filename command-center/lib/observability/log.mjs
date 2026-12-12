// Logs estruturados (uma linha JSON por evento) com redação de segredos.
// O journald recebe o stdout do serviço; nada aqui grava em disco.

const SECRET_KEY = /(authorization|token|password|senha|secret|cookie|auth|credential|csrf)/i;
const BEARER = /Bearer\s+[A-Za-z0-9._~+/=-]+/g;
const MAX_STRING = 500;

/**
 * Remove segredos recursivamente de um valor antes de registrá-lo.
 * @param {unknown} value
 * @param {number} [depth]
 * @returns {unknown}
 */
export function redact(value, depth = 0) {
  if (depth > 5) return '[profundidade]';
  if (typeof value === 'string') {
    const clean = value.replace(BEARER, 'Bearer [redigido]');
    return clean.length > MAX_STRING ? `${clean.slice(0, MAX_STRING)}…` : clean;
  }
  if (Array.isArray(value)) return value.slice(0, 50).map(item => redact(item, depth + 1));
  if (value && typeof value === 'object') {
    if (value instanceof Error) return { name: value.name, message: redact(value.message, depth + 1) };
    /** @type {Record<string, unknown>} */
    const out = {};
    for (const [key, item] of Object.entries(value)) {
      out[key] = SECRET_KEY.test(key) ? '[redigido]' : redact(item, depth + 1);
    }
    return out;
  }
  return value;
}

/**
 * @typedef {'debug'|'info'|'warn'|'error'} Level
 * @typedef {{ debug: Function, info: Function, warn: Function, error: Function, audit: Function }} Logger
 */

const order = { debug: 10, info: 20, warn: 30, error: 40 };

/**
 * @param {{ level?: Level, write?: (line: string) => void, now?: () => number }} [options]
 * @returns {Logger}
 */
export function createLogger(options = {}) {
  const min = order[options.level || 'info'];
  const write = options.write || (line => process.stdout.write(`${line}\n`));
  const now = options.now || Date.now;
  /** @param {Level} level @param {string} event @param {Record<string, unknown>} [fields] */
  const emit = (level, event, fields = {}) => {
    if (order[level] < min) return;
    write(JSON.stringify({ ts: new Date(now()).toISOString(), level, event, ...(/** @type {object} */ (redact(fields))) }));
  };
  return {
    debug: (event, fields) => emit('debug', event, fields),
    info: (event, fields) => emit('info', event, fields),
    warn: (event, fields) => emit('warn', event, fields),
    error: (event, fields) => emit('error', event, fields),
    // Auditoria: sempre emitida, com categoria fixa para filtro no journald.
    audit: (action, fields) => write(JSON.stringify({
      ts: new Date(now()).toISOString(), level: 'audit', event: 'audit', action, ...(/** @type {object} */ (redact(fields))),
    })),
  };
}

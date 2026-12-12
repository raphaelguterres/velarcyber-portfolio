// Cliente JSON-RPC do Zabbix para uso exclusivo no servidor.
// Lista fixa de métodos de leitura, timeout, limite de bytes, cache com TTL,
// single-flight, limite de concorrência, retry com backoff e circuit breaker.

export const READ_METHODS = Object.freeze([
  'apiinfo.version',
  'host.get',
  'hostgroup.get',
  'item.get',
  'history.get',
  'trend.get',
  'trigger.get',
  'problem.get',
  'event.get',
  'httptest.get',
]);

const NO_AUTH_METHODS = new Set(['apiinfo.version']);

export class ZabbixError extends Error {
  /**
   * @param {'network'|'timeout'|'http'|'rpc'|'auth'|'too_large'|'invalid'|'circuit_open'|'method_not_allowed'|'not_configured'} kind
   * @param {string} message
   */
  constructor(kind, message) {
    super(message);
    this.kind = kind;
  }
  get retryable() {
    return this.kind === 'network' || this.kind === 'timeout';
  }
}

/**
 * @typedef {object} CallMeta
 * @property {'zabbix'} source
 * @property {number} fetchedAt
 * @property {boolean} cached
 * @property {boolean} stale
 *
 * @typedef {{ state: 'ok'|'degraded'|'unavailable'|'auth_error'|'not_configured', breaker: 'closed'|'open'|'half_open',
 *   lastSuccessAt: number|null, lastErrorAt: number|null, lastError: string|null, consecutiveFailures: number }} ClientStatus
 */

/**
 * Lê o corpo da resposta com limite de bytes.
 * @param {Response} response
 * @param {number} maxBytes
 */
async function readLimited(response, maxBytes) {
  const declared = Number(response.headers.get('content-length'));
  if (Number.isFinite(declared) && declared > maxBytes) throw new ZabbixError('too_large', 'Resposta do Zabbix acima do limite');
  if (!response.body) return '';
  const reader = response.body.getReader();
  const chunks = [];
  let size = 0;
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    size += value.length;
    if (size > maxBytes) {
      await reader.cancel().catch(() => {});
      throw new ZabbixError('too_large', 'Resposta do Zabbix acima do limite');
    }
    chunks.push(value);
  }
  return Buffer.concat(chunks).toString('utf8');
}

/** @param {number} ms */
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));

/**
 * Ordena chaves para que parâmetros equivalentes gerem a mesma chave de cache.
 * @param {unknown} value
 * @returns {string}
 */
export function stableKey(value) {
  if (Array.isArray(value)) return `[${value.map(stableKey).join(',')}]`;
  if (value && typeof value === 'object') {
    return `{${Object.keys(value).sort().map(key => `${JSON.stringify(key)}:${stableKey(/** @type {any} */ (value)[key])}`).join(',')}}`;
  }
  return JSON.stringify(value);
}

/**
 * @param {object} options
 * @param {string|null} options.url
 * @param {string|null} options.token
 * @param {number} [options.timeoutMs]
 * @param {number} [options.maxBytes]
 * @param {number} [options.concurrency]
 * @param {number} [options.retries]
 * @param {number[]} [options.backoffMs]
 * @param {number} [options.failureThreshold]
 * @param {number} [options.cooldownMs]
 * @param {number} [options.staleMaxMs]
 * @param {typeof fetch} [options.fetchImpl]
 * @param {() => number} [options.now]
 * @param {import('../../observability/log.mjs').Logger} [options.logger]
 * @param {ReturnType<typeof import('../../observability/metrics.mjs').createMetrics>} [options.metrics]
 */
export function createZabbixClient(options) {
  const {
    url, token,
    timeoutMs = 5000,
    maxBytes = 2 * 1024 * 1024,
    concurrency = 2,
    retries = 2,
    backoffMs = [500, 1500],
    failureThreshold = 5,
    cooldownMs = 30_000,
    staleMaxMs = 60 * 60_000,
    fetchImpl = fetch,
    now = Date.now,
    logger,
    metrics,
  } = options;
  const configured = !!(url && token);

  /** @type {Map<string, { value: unknown, fetchedAt: number, expiresAt: number }>} */
  const cache = new Map();
  /** @type {Map<string, Promise<unknown>>} */
  const inflight = new Map();
  let active = 0;
  /** @type {Array<() => void>} */
  const queue = [];
  let id = 0;

  /** @type {ClientStatus} */
  const status = {
    state: configured ? 'degraded' : 'not_configured',
    breaker: 'closed',
    lastSuccessAt: null,
    lastErrorAt: null,
    lastError: null,
    consecutiveFailures: 0,
  };
  let openedAt = 0;

  async function acquire() {
    if (active < concurrency) {
      active += 1;
      return;
    }
    await new Promise(resolve => queue.push(() => resolve(undefined)));
    active += 1;
  }
  function release() {
    active -= 1;
    queue.shift()?.();
  }

  function breakerAllows() {
    if (status.breaker !== 'open') return true;
    if (now() - openedAt >= cooldownMs) {
      status.breaker = 'half_open';
      return true;
    }
    return false;
  }

  function recordSuccess() {
    status.consecutiveFailures = 0;
    status.breaker = 'closed';
    status.state = 'ok';
    status.lastSuccessAt = now();
  }

  /** @param {ZabbixError} error */
  function recordFailure(error) {
    status.consecutiveFailures += 1;
    status.lastErrorAt = now();
    status.lastError = error.kind;
    if (error.kind === 'auth') status.state = 'auth_error';
    if (status.breaker === 'half_open' || status.consecutiveFailures >= failureThreshold) {
      if (status.breaker !== 'open') logger?.warn('zabbix.circuit_open', { failures: status.consecutiveFailures, kind: error.kind });
      status.breaker = 'open';
      openedAt = now();
      if (status.state !== 'auth_error') status.state = 'unavailable';
    } else if (status.state !== 'auth_error') {
      status.state = 'degraded';
    }
  }

  /** @param {string} method @param {object} params */
  async function requestOnce(method, params) {
    /** @type {Record<string, string>} */
    const headers = { 'Content-Type': 'application/json-rpc', Accept: 'application/json' };
    if (!NO_AUTH_METHODS.has(method)) headers.Authorization = `Bearer ${token}`;
    let response;
    try {
      response = await fetchImpl(/** @type {string} */ (url), {
        method: 'POST',
        redirect: 'error',
        headers,
        body: JSON.stringify({ jsonrpc: '2.0', method, params, id: ++id }),
        signal: AbortSignal.timeout(timeoutMs),
      });
    } catch (error) {
      const name = /** @type {Error} */ (error)?.name;
      throw new ZabbixError(name === 'TimeoutError' || name === 'AbortError' ? 'timeout' : 'network', 'Zabbix inacessível');
    }
    if (response.status === 401 || response.status === 403) {
      await response.body?.cancel().catch(() => {});
      throw new ZabbixError('auth', 'Zabbix recusou a autenticação');
    }
    if (!response.ok) {
      await response.body?.cancel().catch(() => {});
      throw new ZabbixError(response.status >= 500 ? 'network' : 'http', `Zabbix respondeu HTTP ${response.status}`);
    }
    const text = await readLimited(response, maxBytes);
    let payload;
    try {
      payload = JSON.parse(text);
    } catch {
      throw new ZabbixError('invalid', 'Resposta do Zabbix não é JSON');
    }
    if (payload?.error) {
      const detail = `${payload.error.message || ''} ${payload.error.data || ''}`;
      if (/not authori[sz]ed|session terminated|re-login|no permissions|api token expired/i.test(detail)) {
        throw new ZabbixError('auth', 'Token do Zabbix sem autorização');
      }
      throw new ZabbixError('rpc', `Erro JSON-RPC ${Number(payload.error.code) || ''}`.trim());
    }
    if (!payload || !Object.hasOwn(payload, 'result')) throw new ZabbixError('invalid', 'Resposta JSON-RPC sem result');
    return payload.result;
  }

  /** @param {string} method @param {object} params */
  async function request(method, params) {
    let attempt = 0;
    for (;;) {
      const started = performance.now();
      try {
        await acquire();
        let result;
        try {
          result = await requestOnce(method, params);
        } finally {
          release();
        }
        const ms = performance.now() - started;
        metrics?.observe(`zabbix.${method}`, ms);
        metrics?.inc('zabbix.calls');
        logger?.debug('zabbix.call', { method, duration_ms: Math.round(ms), ok: true });
        recordSuccess();
        return result;
      } catch (error) {
        const failure = error instanceof ZabbixError ? error : new ZabbixError('network', 'Falha inesperada');
        metrics?.inc('zabbix.errors');
        logger?.warn('zabbix.call', { method, duration_ms: Math.round(performance.now() - started), ok: false, kind: failure.kind, attempt });
        if (failure.retryable && attempt < retries && status.breaker !== 'half_open') {
          await sleep(backoffMs[Math.min(attempt, backoffMs.length - 1)] * (0.75 + Math.random() * 0.5));
          attempt += 1;
          continue;
        }
        recordFailure(failure);
        throw failure;
      }
    }
  }

  /**
   * @param {string} method
   * @param {object} [params]
   * @param {{ ttlMs?: number }} [callOptions]
   * @returns {Promise<{ result: any, meta: CallMeta }>}
   */
  async function call(method, params = {}, callOptions = {}) {
    if (!READ_METHODS.includes(method)) throw new ZabbixError('method_not_allowed', `Método não permitido: ${method}`);
    if (!configured) throw new ZabbixError('not_configured', 'Integração com o Zabbix não configurada');
    const ttlMs = callOptions.ttlMs ?? 60_000;
    const key = `${method}:${stableKey(params)}`;
    const entry = cache.get(key);
    if (entry && entry.expiresAt > now()) {
      metrics?.inc('zabbix.cache_hits');
      return { result: entry.value, meta: { source: 'zabbix', fetchedAt: entry.fetchedAt, cached: true, stale: false } };
    }
    const serveStale = (/** @type {ZabbixError} */ error) => {
      if (entry && now() - entry.fetchedAt <= staleMaxMs && error.kind !== 'auth') {
        return { result: entry.value, meta: /** @type {CallMeta} */ ({ source: 'zabbix', fetchedAt: entry.fetchedAt, cached: true, stale: true }) };
      }
      throw error;
    };
    if (!breakerAllows()) return serveStale(new ZabbixError('circuit_open', 'Integração com o Zabbix suspensa temporariamente'));
    let pending = inflight.get(key);
    if (!pending) {
      pending = request(method, params).then(value => {
        cache.set(key, { value, fetchedAt: now(), expiresAt: now() + ttlMs });
        if (cache.size > 500) cache.delete(/** @type {string} */ (cache.keys().next().value));
        return value;
      }).finally(() => inflight.delete(key));
      inflight.set(key, pending);
    }
    try {
      const result = await pending;
      const fresh = /** @type {{ fetchedAt: number }} */ (cache.get(key));
      return { result, meta: { source: 'zabbix', fetchedAt: fresh.fetchedAt, cached: false, stale: false } };
    } catch (error) {
      return serveStale(/** @type {ZabbixError} */ (error));
    }
  }

  return {
    call,
    configured,
    /** @returns {ClientStatus} */
    status: () => ({ ...status, breaker: status.breaker === 'open' && now() - openedAt >= cooldownMs ? 'half_open' : status.breaker }),
    cacheSize: () => cache.size,
  };
}

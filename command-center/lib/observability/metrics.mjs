// Métricas internas em memória: contadores e latências por rota/fonte.

const WINDOW = 200;

export function createMetrics() {
  const startedAt = Date.now();
  /** @type {Map<string, number>} */
  const counters = new Map();
  /** @type {Map<string, number[]>} */
  const latencies = new Map();

  /** @param {string} name @param {number} [by] */
  function inc(name, by = 1) {
    counters.set(name, (counters.get(name) || 0) + by);
  }

  /** @param {string} name @param {number} ms */
  function observe(name, ms) {
    const list = latencies.get(name) || [];
    list.push(ms);
    if (list.length > WINDOW) list.shift();
    latencies.set(name, list);
  }

  /** @param {number[]} sorted @param {number} p */
  const pct = (sorted, p) => sorted.length ? sorted[Math.min(sorted.length - 1, Math.floor(p * sorted.length))] : null;

  function snapshot() {
    /** @type {Record<string, {count: number, p50: number|null, p95: number|null}>} */
    const timing = {};
    for (const [name, list] of latencies) {
      const sorted = [...list].sort((a, b) => a - b);
      timing[name] = { count: sorted.length, p50: pct(sorted, 0.5), p95: pct(sorted, 0.95) };
    }
    return {
      uptime_s: Math.round((Date.now() - startedAt) / 1000),
      memory_rss_bytes: process.memoryUsage().rss,
      counters: Object.fromEntries(counters),
      timing,
    };
  }

  return { inc, observe, snapshot };
}

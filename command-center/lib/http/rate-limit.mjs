// Limitador de janela deslizante simples, em memória.

/**
 * @param {{ limit: number, windowMs: number, now?: () => number, maxKeys?: number }} options
 */
export function createRateLimiter({ limit, windowMs, now = Date.now, maxKeys = 10_000 }) {
  /** @type {Map<string, number[]>} */
  const hits = new Map();

  /** @param {string} key */
  function prune(key) {
    const cutoff = now() - windowMs;
    const list = (hits.get(key) || []).filter(time => time > cutoff);
    if (list.length) hits.set(key, list);
    else hits.delete(key);
    return list;
  }

  return {
    /** Registra uma tentativa e informa se ainda está dentro do limite. @param {string} key */
    hit(key) {
      const list = prune(key);
      if (list.length >= limit) return { allowed: false, retryAfterS: Math.ceil((list[0] + windowMs - now()) / 1000) };
      if (!hits.has(key) && hits.size >= maxKeys) {
        const oldest = hits.keys().next().value;
        if (oldest !== undefined) hits.delete(oldest);
      }
      list.push(now());
      hits.set(key, list);
      return { allowed: true, remaining: limit - list.length };
    },
    /** @param {string} key */
    blocked(key) {
      return prune(key).length >= limit;
    },
    /** @param {string} key */
    reset(key) {
      hits.delete(key);
    },
  };
}

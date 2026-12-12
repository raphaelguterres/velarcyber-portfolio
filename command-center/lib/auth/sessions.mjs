// Sessões em memória: identificador aleatório de 256 bits, expiração ociosa e absoluta,
// token CSRF por sessão. Um reinício do serviço encerra todas as sessões (intencional).

import { randomBytes, timingSafeEqual } from 'node:crypto';

export const COOKIE = 'vcc_session';

/**
 * @typedef {{ id: string, username: string, role: import('./roles.mjs').Role, csrf: string, createdAt: number, lastSeen: number }} Session
 */

/**
 * @param {{ idleMs: number, absoluteMs: number, maxSessions?: number, now?: () => number }} options
 */
export function createSessionStore({ idleMs, absoluteMs, maxSessions = 100, now = Date.now }) {
  /** @type {Map<string, Session>} */
  const sessions = new Map();

  /** @param {Session} session */
  const expired = session => now() - session.lastSeen > idleMs || now() - session.createdAt > absoluteMs;

  function sweep() {
    for (const [id, session] of sessions) if (expired(session)) sessions.delete(id);
  }

  return {
    /** @param {string} username @param {import('./roles.mjs').Role} role */
    create(username, role) {
      sweep();
      if (sessions.size >= maxSessions) {
        const oldest = [...sessions.values()].sort((a, b) => a.lastSeen - b.lastSeen)[0];
        sessions.delete(oldest.id);
      }
      const session = {
        id: randomBytes(32).toString('base64url'),
        username,
        role,
        csrf: randomBytes(32).toString('base64url'),
        createdAt: now(),
        lastSeen: now(),
      };
      sessions.set(session.id, session);
      return session;
    },
    /** @param {string|undefined} id */
    get(id) {
      if (!id || !/^[A-Za-z0-9_-]{43}$/.test(id)) return null;
      const session = sessions.get(id);
      if (!session) return null;
      if (expired(session)) {
        sessions.delete(id);
        return null;
      }
      session.lastSeen = now();
      return session;
    },
    /** @param {string} id */
    destroy(id) {
      sessions.delete(id);
    },
    /** @param {string} username */
    destroyUser(username) {
      for (const [id, session] of sessions) if (session.username === username) sessions.delete(id);
    },
    size: () => (sweep(), sessions.size),
  };
}

/** @param {string} a @param {string} b */
export function safeEqual(a, b) {
  const left = Buffer.from(String(a));
  const right = Buffer.from(String(b));
  return left.length === right.length && timingSafeEqual(left, right);
}

/**
 * @param {string|undefined} header
 * @returns {Record<string, string>}
 */
export function parseCookies(header) {
  /** @type {Record<string, string>} */
  const out = {};
  if (!header) return out;
  for (const part of header.split(';').slice(0, 50)) {
    const index = part.indexOf('=');
    if (index < 1) continue;
    const name = part.slice(0, index).trim();
    if (!Object.hasOwn(out, name)) out[name] = part.slice(index + 1).trim();
  }
  return out;
}

/**
 * @param {string} value
 * @param {{ secure: boolean, maxAgeS?: number }} options
 */
export function sessionCookie(value, { secure, maxAgeS }) {
  const parts = [`${COOKIE}=${value}`, 'Path=/', 'HttpOnly', 'SameSite=Strict'];
  if (secure) parts.push('Secure');
  if (maxAgeS !== undefined) parts.push(`Max-Age=${maxAgeS}`);
  return parts.join('; ');
}

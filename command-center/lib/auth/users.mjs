// Repositório de usuários a partir de um arquivo JSON administrado pelo root.
// Formato: { "users": [ { "username": "...", "role": "viewer|operator|admin", "password": "scrypt$...", "disabled": false } ] }

import { readFileSync, statSync } from 'node:fs';
import { isRole } from './roles.mjs';
import { isValidHash } from './passwords.mjs';

const USERNAME = /^[a-z][a-z0-9._-]{2,31}$/;

/**
 * @typedef {{ username: string, role: import('./roles.mjs').Role, password: string, disabled: boolean }} UserRecord
 */

/**
 * @param {unknown} data
 * @returns {Map<string, UserRecord>}
 */
export function parseUsers(data) {
  const list = data && typeof data === 'object' && Array.isArray(/** @type {any} */ (data).users) ? /** @type {any} */ (data).users : null;
  if (!list) throw new Error('Arquivo de usuários sem a lista "users"');
  /** @type {Map<string, UserRecord>} */
  const users = new Map();
  for (const [index, entry] of list.entries()) {
    if (!entry || typeof entry !== 'object') throw new Error(`Usuário ${index} inválido`);
    const { username, role, password, disabled = false } = entry;
    if (typeof username !== 'string' || !USERNAME.test(username)) throw new Error(`Nome de usuário inválido na posição ${index}`);
    if (!isRole(role)) throw new Error(`Papel inválido para ${username}`);
    if (!isValidHash(password)) throw new Error(`Hash de senha inválido para ${username}`);
    if (users.has(username)) throw new Error(`Usuário duplicado: ${username}`);
    users.set(username, { username, role, password, disabled: !!disabled });
  }
  return users;
}

/**
 * Lê o arquivo e recusa permissões abertas para outros usuários (POSIX).
 * @param {string} path
 */
export function loadUsersFile(path) {
  if (process.platform !== 'win32') {
    const mode = statSync(path).mode & 0o777;
    if (mode & 0o007) throw new Error(`${path} não pode ser legível por outros usuários (modo ${mode.toString(8)})`);
  }
  return parseUsers(JSON.parse(readFileSync(path, 'utf8')));
}

/**
 * @param {Map<string, UserRecord>} users
 */
export function createUserStore(users) {
  return {
    /** @param {unknown} username */
    find(username) {
      if (typeof username !== 'string' || !USERNAME.test(username)) return null;
      const user = users.get(username);
      return user && !user.disabled ? user : null;
    },
    count: () => users.size,
  };
}

// Papéis do Command Center, do menor para o maior privilégio.

export const ROLES = /** @type {const} */ (['viewer', 'operator', 'admin']);

/** @typedef {typeof ROLES[number]} Role */

/** @param {unknown} role @returns {role is Role} */
export function isRole(role) {
  return typeof role === 'string' && /** @type {readonly string[]} */ (ROLES).includes(role);
}

/**
 * @param {Role} actual
 * @param {Role} required
 */
export function hasRole(actual, required) {
  return ROLES.indexOf(actual) >= ROLES.indexOf(required);
}

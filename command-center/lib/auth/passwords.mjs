// Hash de senha com scrypt (node:crypto), sem dependências externas.
// Formato: scrypt$<N>$<r>$<p>$<salt base64url>$<hash base64url>

import { randomBytes, scrypt as scryptCb, timingSafeEqual } from 'node:crypto';

const DEFAULTS = { N: 2 ** 15, r: 8, p: 1, keyLength: 32 };
const MIN_PASSWORD = 12;
const MAX_PASSWORD = 256;

/**
 * @param {string} password @param {Buffer} salt @param {number} N @param {number} r @param {number} p @param {number} keyLength
 * @returns {Promise<Buffer>}
 */
function derive(password, salt, N, r, p, keyLength) {
  return new Promise((resolve, reject) => {
    scryptCb(password.normalize('NFKC'), salt, keyLength, { N, r, p, maxmem: 256 * N * r }, (error, key) => {
      if (error) reject(error);
      else resolve(key);
    });
  });
}

/** @param {string} password */
export function passwordPolicyError(password) {
  if (typeof password !== 'string') return 'Senha inválida.';
  if (password.length < MIN_PASSWORD) return `A senha precisa ter pelo menos ${MIN_PASSWORD} caracteres.`;
  if (password.length > MAX_PASSWORD) return 'Senha longa demais.';
  return null;
}

/**
 * @param {string} password
 * @param {{ N?: number, r?: number, p?: number }} [params]
 */
export async function hashPassword(password, params = {}) {
  const problem = passwordPolicyError(password);
  if (problem) throw new Error(problem);
  const { N, r, p, keyLength } = { ...DEFAULTS, ...params };
  const salt = randomBytes(16);
  const key = await derive(password, salt, N, r, p, keyLength);
  return ['scrypt', N, r, p, salt.toString('base64url'), key.toString('base64url')].join('$');
}

const PATTERN = /^scrypt\$(\d+)\$(\d+)\$(\d+)\$([A-Za-z0-9_-]{16,64})\$([A-Za-z0-9_-]{32,128})$/;

/** @param {string} stored */
export function isValidHash(stored) {
  const match = typeof stored === 'string' && stored.match(PATTERN);
  if (!match) return false;
  const [N, r, p] = match.slice(1, 4).map(Number);
  return N >= 2 ** 14 && N <= 2 ** 20 && (N & (N - 1)) === 0 && r >= 8 && r <= 16 && p >= 1 && p <= 4;
}

/**
 * @param {string} password
 * @param {string} stored
 * @returns {Promise<boolean>}
 */
export async function verifyPassword(password, stored) {
  if (typeof password !== 'string' || password.length > MAX_PASSWORD || !isValidHash(stored)) return false;
  const [, N, r, p, salt, hash] = /** @type {RegExpMatchArray} */ (stored.match(PATTERN));
  const expected = Buffer.from(hash, 'base64url');
  const actual = await derive(password, Buffer.from(salt, 'base64url'), Number(N), Number(r), Number(p), expected.length);
  return actual.length === expected.length && timingSafeEqual(actual, expected);
}

// Hash fixo usado para igualar o tempo de resposta quando o usuário não existe.
let dummy = null;
export async function dummyVerify(password) {
  dummy ||= await hashPassword('velar-dummy-password-0000');
  await verifyPassword(typeof password === 'string' ? password : '', dummy);
  return false;
}

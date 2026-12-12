// Carrega e valida a configuração. Segredos nunca vêm de variáveis de ambiente:
// o token do Zabbix é lido de um arquivo de credencial (systemd LoadCredential).

import { readFileSync } from 'node:fs';
import { join } from 'node:path';

/**
 * @typedef {object} ZabbixConfig
 * @property {string|null} url
 * @property {string|null} tokenFile
 * @property {string[]} hostIds
 * @property {number} timeoutMs
 *
 * @typedef {object} AppConfig
 * @property {'production'|'development'} environment
 * @property {string} bind
 * @property {number} port
 * @property {boolean} secureCookies
 * @property {string|null} usersFile
 * @property {{ idleMinutes: number, absoluteHours: number }} session
 * @property {ZabbixConfig} zabbix
 * @property {boolean} fixtures
 */

const LOOPBACK = new Set(['127.0.0.1', '::1']);

/** @param {unknown} value @param {string} name */
function port(value, name) {
  const n = Number(value);
  if (!Number.isInteger(n) || n < 1024 || n > 65535) throw new Error(`${name} inválida`);
  return n;
}

/** @param {unknown} value @param {number} min @param {number} max @param {string} name */
function bounded(value, min, max, name) {
  const n = Number(value);
  if (!Number.isFinite(n) || n < min || n > max) throw new Error(`${name} fora do intervalo ${min}–${max}`);
  return n;
}

/**
 * @param {Record<string, any>} raw
 * @param {{ dev?: boolean }} [options]
 * @returns {AppConfig}
 */
export function validateConfig(raw, options = {}) {
  const dev = !!options.dev;
  const environment = dev ? 'development' : (raw.environment || 'production');
  if (!['production', 'development'].includes(environment)) throw new Error('environment inválido');
  const bind = raw.bind || '127.0.0.1';
  if (!LOOPBACK.has(bind)) throw new Error('bind deve ser loopback (127.0.0.1 ou ::1)');
  const zabbix = raw.zabbix || {};
  let url = null;
  if (zabbix.url) {
    const parsed = new URL(zabbix.url);
    if (!['http:', 'https:'].includes(parsed.protocol)) throw new Error('zabbix.url deve usar http ou https');
    if (parsed.username || parsed.password) throw new Error('zabbix.url não pode conter credenciais');
    if (!parsed.pathname.endsWith('/api_jsonrpc.php')) throw new Error('zabbix.url deve apontar para api_jsonrpc.php');
    url = parsed.href;
  }
  const hostIds = Array.isArray(zabbix.hostIds) ? zabbix.hostIds.map(String) : [];
  if (!hostIds.every(id => /^\d{1,20}$/.test(id))) throw new Error('zabbix.hostIds deve conter apenas IDs numéricos');
  const session = raw.session || {};
  const config = {
    environment: /** @type {'production'|'development'} */ (environment),
    bind,
    port: port(raw.port ?? 8790, 'port'),
    secureCookies: raw.secureCookies === undefined ? !dev : !!raw.secureCookies,
    usersFile: raw.usersFile || null,
    session: {
      idleMinutes: bounded(session.idleMinutes ?? 30, 5, 240, 'session.idleMinutes'),
      absoluteHours: bounded(session.absoluteHours ?? 8, 1, 24, 'session.absoluteHours'),
    },
    zabbix: {
      url,
      tokenFile: zabbix.tokenFile || null,
      hostIds,
      timeoutMs: bounded(zabbix.timeoutMs ?? 5000, 500, 15000, 'zabbix.timeoutMs'),
    },
    fixtures: dev && raw.fixtures !== false,
  };
  if (environment === 'production' && !config.usersFile) throw new Error('usersFile é obrigatório em produção');
  if (environment === 'production' && raw.fixtures) throw new Error('fixtures não são permitidas em produção');
  return config;
}

/**
 * Lê o token do Zabbix: primeiro do diretório de credenciais do systemd, depois do arquivo configurado.
 * @param {AppConfig} config
 * @param {NodeJS.ProcessEnv} [env]
 * @returns {string|null}
 */
export function readZabbixToken(config, env = process.env) {
  const candidates = [];
  if (env.CREDENTIALS_DIRECTORY) candidates.push(join(env.CREDENTIALS_DIRECTORY, 'zabbix-token'));
  if (config.zabbix.tokenFile) candidates.push(config.zabbix.tokenFile);
  for (const path of candidates) {
    try {
      const token = readFileSync(path, 'utf8').trim();
      if (/^[A-Za-z0-9]{32,128}$/.test(token)) return token;
      throw new Error('Formato de token do Zabbix inválido');
    } catch (error) {
      if (/** @type {NodeJS.ErrnoException} */ (error).code === 'ENOENT') continue;
      throw error;
    }
  }
  return null;
}

/**
 * @param {{ argv?: string[], env?: NodeJS.ProcessEnv }} [options]
 * @returns {AppConfig}
 */
export function loadConfig(options = {}) {
  const argv = options.argv || process.argv.slice(2);
  const env = options.env || process.env;
  const dev = argv.includes('--dev');
  const path = env.CC_CONFIG;
  const raw = path ? JSON.parse(readFileSync(path, 'utf8')) : {};
  if (!path && !dev) throw new Error('Defina CC_CONFIG ou use --dev');
  if (argv.includes('--no-fixtures')) raw.fixtures = false;
  return validateConfig(raw, { dev });
}

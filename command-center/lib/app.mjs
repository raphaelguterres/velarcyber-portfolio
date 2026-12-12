// Composição do servidor HTTP: estáticos, autenticação, API e SSE.

import { randomUUID } from 'node:crypto';
import { readdirSync, readFileSync, statSync } from 'node:fs';
import { extname, join, relative, sep } from 'node:path';
import { fileURLToPath } from 'node:url';
import { HttpError, readJson, sendError, sendJson } from './http/respond.mjs';
import { allowedHosts, applySecurityHeaders, crossSite, hostAllowed, sameOrigin } from './http/security.mjs';
import { createRateLimiter } from './http/rate-limit.mjs';
import { COOKIE, createSessionStore, parseCookies, safeEqual, sessionCookie } from './auth/sessions.mjs';
import { hasRole } from './auth/roles.mjs';
import { dummyVerify, verifyPassword } from './auth/passwords.mjs';
import { createMonitoringService, unavailableMeta } from './domain/monitoring.mjs';
import { createOperationsService } from './domain/operations.mjs';
import { SEVERITIES } from './integrations/zabbix/normalize.mjs';

const VERSION = '0.1.0';
const PUBLIC_DIR = fileURLToPath(new URL('../public/', import.meta.url));
const TYPES = {
  '.html': 'text/html; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.mjs': 'text/javascript; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.svg': 'image/svg+xml',
  '.woff2': 'font/woff2',
};

/** Carrega os arquivos públicos em memória com lista fechada de rotas. */
function loadAssets(dir = PUBLIC_DIR) {
  /** @type {Map<string, { type: string, body: Buffer }>} */
  const assets = new Map();
  const walk = (/** @type {string} */ current) => {
    for (const name of readdirSync(current)) {
      const path = join(current, name);
      if (statSync(path).isDirectory()) walk(path);
      else if (Object.hasOwn(TYPES, extname(name))) {
        const route = `/${relative(dir, path).split(sep).join('/')}`;
        assets.set(route, { type: TYPES[/** @type {keyof typeof TYPES} */ (extname(name))], body: readFileSync(path) });
      }
    }
  };
  walk(dir);
  const index = assets.get('/index.html');
  if (index) assets.set('/', index);
  return assets;
}

/**
 * @param {object} deps
 * @param {import('./config.mjs').AppConfig} deps.config
 * @param {ReturnType<typeof import('./auth/users.mjs').createUserStore>} deps.users
 * @param {import('./observability/log.mjs').Logger} deps.logger
 * @param {ReturnType<typeof import('./observability/metrics.mjs').createMetrics>} deps.metrics
 * @param {import('./domain/monitoring.mjs').ZabbixLike} deps.zabbix
 * @param {() => number} [deps.now]
 */
export function createApp({ config, users, logger, metrics, zabbix, now = Date.now }) {
  const assets = loadAssets();
  const hosts = allowedHosts(config.port);
  const sessions = createSessionStore({
    idleMs: config.session.idleMinutes * 60_000,
    absoluteMs: config.session.absoluteHours * 3_600_000,
    now,
  });
  const loginByUser = createRateLimiter({ limit: 5, windowMs: 10 * 60_000, now });
  const loginByClient = createRateLimiter({ limit: 20, windowMs: 10 * 60_000, now });
  const apiBySession = createRateLimiter({ limit: 120, windowMs: 60_000, now });
  const monitoring = createMonitoringService(zabbix, { hostIds: config.zabbix.hostIds, now });
  const operations = createOperationsService(zabbix, { now });

  /** Host principal: o primeiro do escopo configurado ou, sem escopo, o primeiro devolvido pelo Zabbix. */
  async function primaryHostId() {
    if (config.zabbix.hostIds.length) return config.zabbix.hostIds[0];
    const first = (await monitoring.hosts()).data.items[0];
    if (!first) throw new HttpError(404, 'not_found', 'Nenhum host no escopo do Zabbix.');
    return first.id;
  }
  const streams = new Set();
  const startedAt = now();

  /** @param {import('node:http').IncomingMessage} request */
  function currentSession(request) {
    return sessions.get(parseCookies(request.headers.cookie)[COOKIE]);
  }

  /**
   * @param {import('node:http').IncomingMessage} request
   * @param {import('./auth/roles.mjs').Role} role
   */
  function requireRole(request, role) {
    const session = currentSession(request);
    if (!session) throw new HttpError(401, 'unauthenticated', 'Sessão ausente ou expirada.');
    if (!hasRole(session.role, role)) {
      logger.audit('access_denied', { user: session.username, path: request.url, required: role });
      throw new HttpError(403, 'forbidden', 'Seu papel não permite esta ação.');
    }
    const limit = apiBySession.hit(session.id);
    if (!limit.allowed) throw new HttpError(429, 'rate_limited', 'Muitas requisições. Aguarde.');
    return session;
  }

  /**
   * @param {import('node:http').IncomingMessage} request
   * @param {import('./auth/sessions.mjs').Session} session
   */
  function requireCsrf(request, session) {
    const token = request.headers['x-csrf-token'];
    if (!sameOrigin(request) || typeof token !== 'string' || !safeEqual(token, session.csrf)) {
      throw new HttpError(403, 'csrf', 'Requisição recusada (origem ou token CSRF).');
    }
  }

  /** @param {() => Promise<any>} producer */
  async function guarded(producer) {
    try {
      return await producer();
    } catch (error) {
      return { data: null, meta: unavailableMeta(error, zabbix) };
    }
  }

  /**
   * @param {import('node:http').IncomingMessage} request
   * @param {import('node:http').ServerResponse} response
   * @param {string} requestId
   */
  async function login(request, response, requestId) {
    if (!sameOrigin(request)) throw new HttpError(403, 'csrf', 'Origem recusada.');
    const client = request.socket.remoteAddress || 'unknown';
    if (loginByClient.blocked(client)) throw new HttpError(429, 'rate_limited', 'Muitas tentativas. Tente mais tarde.');
    const body = await readJson(request, 1024);
    const username = typeof body.username === 'string' ? body.username.trim().toLowerCase() : '';
    const password = body.password;
    if (loginByUser.blocked(username)) {
      logger.audit('login_blocked', { user: username, request_id: requestId });
      throw new HttpError(429, 'rate_limited', 'Muitas tentativas. Tente mais tarde.');
    }
    const user = users.find(username);
    const ok = user ? await verifyPassword(String(password ?? ''), user.password) : await dummyVerify(password);
    if (!ok || !user) {
      loginByUser.hit(username);
      loginByClient.hit(client);
      metrics.inc('auth.login_failed');
      logger.audit('login_failed', { user: username.slice(0, 32), request_id: requestId });
      throw new HttpError(401, 'invalid_credentials', 'Usuário ou senha inválidos.');
    }
    loginByUser.reset(username);
    const session = sessions.create(user.username, user.role);
    metrics.inc('auth.login_ok');
    logger.audit('login', { user: user.username, role: user.role, request_id: requestId });
    sendJson(response, 200, { user: user.username, role: user.role, csrf: session.csrf }, {
      'Set-Cookie': sessionCookie(session.id, { secure: config.secureCookies }),
    });
  }

  /** @param {import('node:http').ServerResponse} response @param {string} payload */
  function writeStream(response, payload) {
    if (response.writableNeedDrain) return response.destroy();
    response.write(payload);
  }

  let lastStream = '';
  async function pushStream() {
    if (!streams.size) return;
    const overview = await monitoring.overview().catch(error => ({ data: null, meta: unavailableMeta(error, zabbix) }));
    const body = JSON.stringify(overview);
    if (body === lastStream) return writeAll(': keep-alive\n\n');
    lastStream = body;
    writeAll(`event: overview\ndata: ${body}\n\n`);
  }
  /** @param {string} payload */
  function writeAll(payload) {
    for (const response of streams) writeStream(/** @type {any} */ (response), payload);
  }
  const streamTimer = setInterval(() => void pushStream(), 30_000);
  streamTimer.unref();

  /**
   * @param {import('node:http').IncomingMessage} request
   * @param {import('node:http').ServerResponse} response
   */
  async function route(request, response, requestId) {
    const url = new URL(request.url || '/', 'http://local');
    const path = url.pathname;
    const method = request.method || 'GET';

    if (path === '/healthz' && method === 'GET') return sendJson(response, 200, { status: 'ok' });
    if (path === '/readyz' && method === 'GET') return sendJson(response, 200, { status: 'ready', version: VERSION });

    if (path.startsWith('/api/')) {
      if (path === '/api/v1/auth/login') {
        if (method !== 'POST') throw new HttpError(405, 'method_not_allowed', 'Use POST.');
        return login(request, response, requestId);
      }
      if (path === '/api/v1/auth/logout') {
        if (method !== 'POST') throw new HttpError(405, 'method_not_allowed', 'Use POST.');
        const session = currentSession(request);
        if (session) {
          requireCsrf(request, session);
          sessions.destroy(session.id);
          logger.audit('logout', { user: session.username, request_id: requestId });
        }
        return sendJson(response, 200, { ok: true }, { 'Set-Cookie': sessionCookie('', { secure: config.secureCookies, maxAgeS: 0 }) });
      }
      if (method !== 'GET') throw new HttpError(405, 'method_not_allowed', 'Método não permitido.');

      if (path === '/api/v1/auth/session') {
        const session = currentSession(request);
        if (!session) throw new HttpError(401, 'unauthenticated', 'Sessão ausente ou expirada.');
        return sendJson(response, 200, { user: session.username, role: session.role, csrf: session.csrf, environment: config.environment, version: VERSION, fixtures: !!zabbix.fixture });
      }
      if (path === '/api/v1/overview') {
        requireRole(request, 'viewer');
        return sendJson(response, 200, await monitoring.overview());
      }
      if (path === '/api/v1/problems') {
        requireRole(request, 'viewer');
        const raw = url.searchParams.get('severity_min');
        const min = raw === null ? 0 : Number(raw);
        if (!Number.isInteger(min) || min < 0 || min > 5) throw new HttpError(400, 'invalid_parameter', 'severity_min deve ser 0–5.');
        const result = await guarded(() => monitoring.problems());
        if (result.data) result.data.items = result.data.items.filter((/** @type {any} */ item) => item.severity_level >= min);
        return sendJson(response, 200, result);
      }
      if (path === '/api/v1/hosts') {
        requireRole(request, 'viewer');
        return sendJson(response, 200, await guarded(() => monitoring.hosts()));
      }
      const metricMatch = path.match(/^\/api\/v1\/hosts\/(\d{1,20})\/metrics$/);
      if (metricMatch) {
        requireRole(request, 'viewer');
        const hostId = metricMatch[1];
        if (config.zabbix.hostIds.length && !config.zabbix.hostIds.includes(hostId)) {
          throw new HttpError(404, 'not_found', 'Host fora do escopo configurado.');
        }
        return sendJson(response, 200, await guarded(() => monitoring.hostMetrics(hostId)));
      }
      if (path === '/api/v1/operations') {
        requireRole(request, 'viewer');
        return sendJson(response, 200, await guarded(async () => operations.snapshot(await primaryHostId())));
      }
      if (path === '/api/v1/admin/integrations') {
        requireRole(request, 'admin');
        return sendJson(response, 200, {
          data: {
            version: VERSION,
            environment: config.environment,
            started_at: startedAt,
            node: process.version,
            sessions: sessions.size(),
            streams: streams.size,
            integrations: [{
              id: 'zabbix',
              name: 'Zabbix',
              configured: zabbix.configured,
              fixture: !!zabbix.fixture,
              ...zabbix.status(),
              cache_entries: zabbix.cacheSize ? /** @type {any} */ (zabbix).cacheSize() : null,
            }, {
              id: 'wazuh', name: 'Wazuh', configured: false, state: 'not_configured',
            }, {
              id: 'backups', name: 'Backups (Restic / B2)', configured: false, state: 'not_configured',
            }],
            metrics: metrics.snapshot(),
          },
          meta: { source: 'command-center', generated_at: now() },
        });
      }
      if (path === '/api/v1/stream') {
        const session = requireRole(request, 'viewer');
        if (streams.size >= 16) throw new HttpError(503, 'too_many_streams', 'Limite de conexões ao vivo atingido.');
        response.writeHead(200, { 'Content-Type': 'text/event-stream; charset=utf-8', 'X-Accel-Buffering': 'no' });
        response.flushHeaders();
        streams.add(response);
        response.on('close', () => streams.delete(response));
        writeStream(response, `retry: 15000\n\n`);
        lastStream = '';
        void pushStream();
        logger.info('stream.open', { user: session.username });
        return;
      }
      throw new HttpError(404, 'not_found', 'Rota inexistente.');
    }

    if (method !== 'GET' && method !== 'HEAD') throw new HttpError(405, 'method_not_allowed', 'Método não permitido.');
    const asset = assets.get(path);
    if (!asset) throw new HttpError(404, 'not_found', 'Arquivo inexistente.');
    response.writeHead(200, { 'Content-Type': asset.type, 'Content-Length': asset.body.length });
    response.end(method === 'HEAD' ? undefined : asset.body);
  }

  /**
   * @param {import('node:http').IncomingMessage} request
   * @param {import('node:http').ServerResponse} response
   */
  async function handle(request, response) {
    const requestId = randomUUID();
    const started = performance.now();
    applySecurityHeaders(response);
    response.setHeader('X-Request-Id', requestId);
    try {
      if (!hostAllowed(request, hosts) || crossSite(request)) throw new HttpError(403, 'forbidden_host', 'Host ou origem recusados.');
      await route(request, response, requestId);
    } catch (error) {
      const known = error instanceof HttpError ? error : new HttpError(500, 'internal', 'Erro interno.');
      if (!(error instanceof HttpError)) logger.error('http.unhandled', { error, request_id: requestId, path: request.url });
      if (!response.headersSent) sendError(response, known, requestId);
      else response.destroy();
    } finally {
      const pathName = (request.url || '').split('?')[0];
      metrics.inc(`http.${response.statusCode}`);
      if (pathName.startsWith('/api/') && pathName !== '/api/v1/stream') metrics.observe(`http ${pathName.replace(/\/\d+(?=\/|$)/g, '/:id')}`, performance.now() - started);
    }
  }

  function close() {
    clearInterval(streamTimer);
    for (const response of streams) /** @type {any} */ (response).end();
    streams.clear();
  }

  return { handle, close, sessions };
}

export { SEVERITIES };

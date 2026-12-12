import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import { randomUUID } from 'node:crypto';
import { areas, collect } from './sources.mjs';
import { buildDailyPlan } from './daily-plan.mjs';
import { createChatBridge } from './chat-start.mjs';

const legacyAddress = process.argv.includes('--demo');
const startChatTask = legacyAddress ? null : await createChatBridge();
const port = Number(process.env.OFFICE_PORT || (legacyAddress ? 8782 : 8781));
const primaryPort = Number(process.env.OFFICE_PRIMARY_PORT || 8781);
if (!Number.isInteger(port) || port < 1 || port > 65535) throw new Error('OFFICE_PORT inválida');
if (legacyAddress && (!Number.isInteger(primaryPort) || primaryPort < 1 || primaryPort > 65535 || primaryPort === port)) {
  throw new Error('OFFICE_PRIMARY_PORT inválida');
}

const files = {
  '/': ['index.html', 'text/html'],
  '/office.css': ['office.css', 'text/css'],
  '/office.js': ['office.js', 'text/javascript'],
  '/scene.js': ['scene.js', 'text/javascript'],
  '/sonic.js': ['sonic.js', 'text/javascript'],
  '/spider-man.js': ['spider-man.js', 'text/javascript'],
  '/camera.js': ['camera.js', 'text/javascript'],
  '/avatar-motion.js': ['avatar-motion.js', 'text/javascript'],
  '/incidents.js': ['incidents.js', 'text/javascript'],
  '/daily-view.js': ['daily-view.js', 'text/javascript'],
};
const assets = new Map(await Promise.all(Object.entries(files).map(async ([route, [file, type]]) => [
  route, { type: `${type}; charset=utf-8`, body: await readFile(new URL(`./public/${file}`, import.meta.url)) },
])));
const stateNames = { ok: 'Normal', warning: 'Atenção', unknown: 'Sem dados', info: 'Documentado', pending: 'Pendente', done: 'Concluído no roadmap' };
const clients = new Set();
const history = [];
const streamId = randomUUID();
let previous;
const lastReadable = new Map();
let packet;
let sequence = 0;

function record(area, status, title, detail, time) {
  history.push({ id: ++sequence, area, status, title, detail, time });
}

function compare(id, current, old, now) {
  if (!old || current.status !== old.status) {
    record(id, current.status, current.headline, current.source, now);
  }
  if (current.status === 'unknown' && !current.items.length) return;
  const baseline = lastReadable.get(id);
  lastReadable.set(id, current);
  const before = new Map(baseline?.items.map(item => [item.key, item]) || []);
  for (const item of current.items) {
    const prior = before.get(item.key);
    before.delete(item.key);
    if (!baseline && (id !== 'alerts' || current.aggregate)) continue;
    const changed = prior?.status !== item.status || prior?.time !== item.time
      || prior?.count !== item.count || id === 'infra' && prior?.detail !== item.detail;
    if (changed) {
      const newCopy = id === 'backup' && item.time && prior?.time !== item.time;
      const action = item.count !== undefined ? 'Contagem atualizada'
        : id === 'alerts' ? (item.status === 'ok' ? 'Recuperado' : 'Aberto')
        : newCopy ? 'Nova cópia registrada' : stateNames[item.status];
      const time = id === 'alerts' || newCopy ? item.time || now : now;
      if (id === 'alerts' && history.some(event => event.area === id && event.title === item.label
        && event.status === item.status && event.time === time)) continue;
      record(id, item.status, item.label, `${action} · ${item.detail}`, time);
    }
  }
  if (id === 'project' || id === 'apps' || id === 'infra') {
    for (const item of before.values()) record(id, 'info', item.label, 'Removido da fonte', now);
  }
}

function write(response, content) {
  if (response.writableNeedDrain) {
    response.destroy();
    return;
  }
  response.write(content);
}

async function refresh() {
  try {
    const [current, daily] = await Promise.all([
      collect(),
      buildDailyPlan().catch(() => ({ status: 'unavailable', tasks: [], source: 'Trilha profissional' })),
    ]);
    const now = Date.now();
    for (const id of areas) compare(id, current[id], previous?.[id], now);
    history.sort((a, b) => b.time - a.time || b.id - a.id);
    history.length = Math.min(history.length, 160);
    previous = current;
    const stations = Object.fromEntries(areas.map(id => {
      const state = current[id];
      return [id, { ...state, items: state.items.map(({ key, ...publicItem }) => publicItem) }];
    }));
    packet = `data: ${JSON.stringify({ demo: false, now, streamId, sequence, stations, history, daily, chatEnabled: !!startChatTask })}\n\n`;
    for (const client of clients) write(client, packet);
  } catch {
    console.error('A coleta do escritório falhou.');
    for (const client of clients) write(client, 'event: collection-error\ndata: {}\n\n');
  } finally {
    setTimeout(refresh, 5000).unref();
  }
}

function respond(response, code, payload) {
  response.writeHead(code, { 'Content-Type': 'application/json; charset=utf-8' }).end(JSON.stringify(payload));
}

async function startDaily(request, response) {
  if (request.headers.origin !== 'http://' + request.headers.host ||
      (request.headers['sec-fetch-site'] && request.headers['sec-fetch-site'] !== 'same-origin')) {
    return respond(response, 403, { error: 'Abra o cartão no escritório local para iniciar.' });
  }
  if (!startChatTask) return respond(response, 503, { error: 'O chat está indisponível neste host.' });
  if (request.headers['content-type']?.split(';')[0].trim().toLowerCase() !== 'application/json') {
    return respond(response, 415, { error: 'Formato de solicitação inválido.' });
  }
  let input;
  try {
    let size = 0;
    const parts = [];
    for await (const chunk of request) {
      size += chunk.length;
      if (size > 1024) return respond(response, 413, { error: 'Solicitação muito longa.' });
      parts.push(chunk);
    }
    input = JSON.parse(Buffer.concat(parts).toString('utf8'));
  } catch {
    return respond(response, 400, { error: 'Solicitação inválida.' });
  }
  if (!input || typeof input.date !== 'string' || typeof input.taskId !== 'string' || Object.keys(input).length !== 2) {
    return respond(response, 400, { error: 'Identificação da tarefa inválida.' });
  }
  const plan = await buildDailyPlan();
  const task = plan.status === 'ready' && plan.date === input.date && plan.tasks.find(item => item.id === input.taskId);
  if (!task) return respond(response, 409, { error: 'O plano mudou. Consulte a tarefa de hoje.' });
  const result = await startChatTask(plan, task);
  const code = result.status === 'pending' ? 202 : result.status.startsWith('queued') ? 201 : 200;
  return respond(response, code, result);
}

const server = createServer((request, response) => {
  response.setHeader('Cache-Control', 'no-store');
  response.setHeader('Content-Security-Policy', "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; font-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'");
  response.setHeader('X-Content-Type-Options', 'nosniff');
  response.setHeader('Referrer-Policy', 'no-referrer');
  const hosts = new Set([`127.0.0.1:${port}`, `localhost:${port}`]);
  if (!hosts.has(request.headers.host) || request.headers['sec-fetch-site'] === 'cross-site') {
    response.writeHead(403).end();
    return;
  }
  if (legacyAddress) {
    if (!['GET', 'HEAD'].includes(request.method)) return response.writeHead(405, { Allow: 'GET, HEAD' }).end();
    if (!assets.has(request.url) && !['/api/events', '/health'].includes(request.url)) return response.writeHead(404).end();
    return response.writeHead(302, { Location: `http://127.0.0.1:${primaryPort}${request.url}` }).end();
  }
  if (request.url === '/api/daily/start') {
    if (request.method !== 'POST') return response.writeHead(405, { Allow: 'POST' }).end();
    void startDaily(request, response).catch(() => {
      if (!response.headersSent) respond(response, 503, { error: 'Envio indisponível. Confira o Codex e tente novamente.' });
    });
    return;
  }
  if (request.method !== 'GET' && request.method !== 'HEAD') {
    response.writeHead(405, { Allow: 'GET, HEAD' }).end();
    return;
  }
  if (request.url === '/health') {
    response.writeHead(200, { 'Content-Type': 'text/plain; charset=utf-8' }).end('ok');
    return;
  }
  if (request.url === '/api/events' && request.method === 'GET') {
    if (clients.size >= 32) {
      response.writeHead(503).end();
      return;
    }
    response.writeHead(200, { 'Content-Type': 'text/event-stream; charset=utf-8' });
    response.flushHeaders();
    clients.add(response);
    response.on('close', () => clients.delete(response));
    write(response, packet || ': coletando\n\n');
    return;
  }
  const asset = assets.get(request.url);
  if (asset) {
    response.writeHead(200, { 'Content-Type': asset.type, 'Content-Length': asset.body.length });
    response.end(request.method === 'HEAD' ? undefined : asset.body);
    return;
  }
  response.writeHead(404).end();
});

server.listen(port, '127.0.0.1', () => {
  console.log(`VELAR Escritório em http://127.0.0.1:${port}`);
  if (!legacyAddress) void refresh();
});

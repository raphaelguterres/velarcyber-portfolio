// Shell da aplicação: sessão, login, navegação por hash e fluxo SSE.

import { h, icon, replace } from './lib/dom.mjs';
import { api, ApiError, setCsrf } from './lib/api.mjs';
import { time } from './lib/format.mjs';
import { tickFreshness } from './components/ui.mjs';
import * as overview from './views/overview.mjs';
import * as infrastructure from './views/infrastructure.mjs';
import * as alerts from './views/alerts.mjs';
import * as admin from './views/admin.mjs';
import { plannedView } from './views/planned.mjs';
import { renderBackup, renderSecurity, renderServices } from './views/operations.mjs';

/** @typedef {{ user: string, role: 'viewer'|'operator'|'admin', csrf: string, environment: string, version: string, fixtures: boolean }} Session */

const ROUTES = [
  { id: 'overview', label: 'Command Center', icon: 'overview', render: overview.render, desc: 'Estado geral da infraestrutura com dados do Zabbix.' },
  { id: 'infrastructure', label: 'Infraestrutura', icon: 'server', render: infrastructure.render, desc: 'Hosts monitorados e métricas atuais.' },
  { id: 'services', label: 'Docker & Serviços', icon: 'container', render: renderServices, desc: 'Contêineres e serviços críticos, a partir do Zabbix.' },
  { id: 'security', label: 'Operações de segurança', icon: 'shield', render: renderSecurity, desc: 'Agente Wazuh e controles da VPS. Eventos do Wazuh ainda não conectados.' },
  { id: 'backup', label: 'Backup & Recuperação', icon: 'database', render: renderBackup, desc: 'Backups local, externo e do Zabbix.' },
  { id: 'alerts', label: 'Alertas', icon: 'bell', render: alerts.render, desc: 'Problemas ativos no Zabbix.' },
  { id: 'incidents', label: 'Histórico de incidentes', icon: 'history', render: plannedView('incidents'), desc: 'Registro de incidentes.' },
  { id: 'admin', label: 'Administração', icon: 'settings', render: admin.render, desc: 'Saúde do backend e das integrações.', role: 'admin' },
];

const app = /** @type {HTMLElement} */ (document.getElementById('app'));
/** @type {Session|null} */
let session = null;
/** @type {(() => void)|void} */
let cleanup;

// ---- Fluxo SSE compartilhado -------------------------------------------------
const listeners = new Set();
/** @type {EventSource|null} */
let source = null;
const stream = {
  /** @param {(payload: any) => void} fn */
  subscribe(fn) {
    listeners.add(fn);
    return () => listeners.delete(fn);
  },
};
function openStream() {
  source?.close();
  source = new EventSource('/api/v1/stream');
  source.addEventListener('overview', event => {
    const payload = JSON.parse(/** @type {MessageEvent} */ (event).data);
    setLive(true);
    for (const fn of listeners) fn(payload);
  });
  source.addEventListener('open', () => setLive(true));
  source.addEventListener('error', () => setLive(false));
}
/** @param {boolean} live */
function setLive(live) {
  const el = document.getElementById('live');
  if (!el) return;
  el.className = `live ${live ? 'live--on' : 'live--off'}`;
  const label = el.querySelector('span:last-child');
  if (label) label.textContent = live ? 'Ao vivo' : 'Reconectando';
}

// ---- Login -------------------------------------------------------------------
function loginView(message = '') {
  source?.close();
  const error = h('p', { class: 'login__error', role: 'alert' }, message);
  const user = /** @type {HTMLInputElement} */ (h('input', { class: 'input', id: 'username', name: 'username', autocomplete: 'username', required: true, autocapitalize: 'none', spellcheck: 'false' }));
  const pass = /** @type {HTMLInputElement} */ (h('input', { class: 'input', id: 'password', name: 'password', type: 'password', autocomplete: 'current-password', required: true }));
  const submit = /** @type {HTMLButtonElement} */ (h('button', { class: 'button button--primary', type: 'submit' }, 'Entrar'));
  const form = h('form', { class: 'login', novalidate: true },
    h('div', { class: 'login__brand' }, brandMark(), h('div', null, h('strong', null, 'VELAR'), h('span', null, 'COMMAND CENTER'))),
    h('h1', { class: 'login__title' }, 'Acesso restrito'),
    h('p', { class: 'login__desc' }, 'Central privada de operações. Acesso apenas pela rota autorizada.'),
    h('label', { for: 'username' }, 'Usuário'), user,
    h('label', { for: 'password' }, 'Senha'), pass,
    error, submit);
  form.addEventListener('submit', async event => {
    event.preventDefault();
    submit.disabled = true;
    error.textContent = '';
    try {
      const result = await api('/api/v1/auth/login', { method: 'POST', body: { username: user.value, password: pass.value } });
      pass.value = '';
      setCsrf(result.csrf);
      await start();
    } catch (failure) {
      error.textContent = failure instanceof ApiError ? failure.message : 'Falha no login.';
      submit.disabled = false;
      pass.focus();
    }
  });
  replace(app, h('main', { class: 'login-page' }, form));
  user.focus();
}

function brandMark() {
  const mark = icon('shield');
  mark.classList.add('brand__mark');
  return mark;
}

// ---- Shell -------------------------------------------------------------------
function visibleRoutes() {
  return ROUTES.filter(route => !route.role || (session && (route.role !== 'admin' || session.role === 'admin')));
}

function shell() {
  const nav = h('nav', { class: 'sidebar', 'aria-label': 'Módulos' },
    h('div', { class: 'brand' }, brandMark(), h('div', null, h('strong', null, 'VELAR'), h('span', null, 'COMMAND CENTER'))),
    h('ul', { class: 'nav' }, visibleRoutes().map(route => h('li', null,
      h('a', { href: `#/${route.id}`, class: 'nav__link', dataset: { route: route.id } }, icon(/** @type {any} */ (route.icon)), h('span', null, route.label))))),
    h('div', { class: 'sidebar__foot' }, h('span', { class: 'mono' }, `v${session?.version}`)));
  const env = session?.environment === 'production'
    ? h('span', { class: 'env env--prod' }, 'PRODUÇÃO')
    : h('span', { class: 'env env--dev' }, session?.fixtures ? 'DEV · DADOS DE TESTE' : 'DESENVOLVIMENTO');
  const logout = h('button', { class: 'button button--ghost', type: 'button', title: 'Sair' }, icon('logout'), h('span', null, 'Sair'));
  logout.addEventListener('click', async () => {
    await api('/api/v1/auth/logout', { method: 'POST', body: {} }).catch(() => {});
    session = null;
    setCsrf('');
    loginView('Sessão encerrada.');
  });
  const toggle = h('button', { class: 'button button--ghost menu-toggle', type: 'button', 'aria-label': 'Abrir menu', 'aria-expanded': 'false' }, icon('menu'));
  toggle.addEventListener('click', () => {
    const open = document.body.classList.toggle('nav-open');
    toggle.setAttribute('aria-expanded', String(open));
  });
  const top = h('header', { class: 'topbar' },
    toggle, env,
    h('div', { class: 'topbar__right' },
      h('span', { id: 'live', class: 'live live--off', role: 'status' }, h('i', { 'aria-hidden': 'true' }), h('span', null, 'Conectando')),
      h('span', { class: 'clock' }, icon('clock'), h('time', { id: 'clock', class: 'mono' }, time(Date.now())), ' BRT'),
      h('span', { class: 'user' }, `${session?.user} · ${session?.role}`),
      logout));
  const heading = h('div', { class: 'page-head' }, h('h1', { id: 'page-title', tabindex: '-1' }), h('p', { id: 'page-desc' }));
  const view = h('div', { id: 'view', class: 'view' });
  replace(app,
    h('a', { class: 'skip', href: '#main' }, 'Pular para o conteúdo'),
    h('div', { class: 'layout' }, nav, h('div', { class: 'main-col' }, top, h('main', { id: 'main' }, heading, view))));
}

async function navigate() {
  const id = location.hash.replace(/^#\//, '') || 'overview';
  const route = visibleRoutes().find(item => item.id === id) || visibleRoutes()[0];
  if (`#/${route.id}` !== location.hash) history.replaceState(null, '', `#/${route.id}`);
  for (const link of document.querySelectorAll('.nav__link')) {
    if (/** @type {HTMLElement} */ (link).dataset.route === route.id) link.setAttribute('aria-current', 'page');
    else link.removeAttribute('aria-current');
  }
  document.body.classList.remove('nav-open');
  const title = /** @type {HTMLElement} */ (document.getElementById('page-title'));
  title.textContent = route.label;
  /** @type {HTMLElement} */ (document.getElementById('page-desc')).textContent = route.desc;
  document.title = `${route.label} · VELAR Command Center`;
  if (typeof cleanup === 'function') cleanup();
  const view = /** @type {HTMLElement} */ (document.getElementById('view'));
  cleanup = await route.render(view, { stream, session });
}

async function start() {
  try {
    session = await api('/api/v1/auth/session');
  } catch {
    loginView();
    return;
  }
  setCsrf(/** @type {Session} */ (session).csrf);
  shell();
  openStream();
  await navigate();
  /** @type {HTMLElement} */ (document.getElementById('page-title')).focus({ preventScroll: true });
}

window.addEventListener('hashchange', () => { if (session) void navigate(); });
window.addEventListener('vcc:unauthenticated', () => {
  if (session) {
    session = null;
    loginView('Sua sessão expirou. Entre novamente.');
  }
});
setInterval(() => {
  const clock = document.getElementById('clock');
  if (clock) clock.textContent = time(Date.now());
  tickFreshness();
}, 1000);

void start();

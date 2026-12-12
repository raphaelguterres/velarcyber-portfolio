// Componentes base do design system (ver docs/command-center/VELAR_DESIGN_SYSTEM.md §7).

import { h, icon } from '../lib/dom.mjs';
import { ago, metricValue, SEVERITY_LABEL, STATE_LABEL } from '../lib/format.mjs';

/** Estado → classe visual. Cor sempre acompanhada de forma e texto. */
const TONE = {
  ok: 'ok', fresh: 'ok', available: 'ok',
  warning: 'warn', degraded: 'warn', stale: 'stale',
  critical: 'crit', unavailable: 'crit', auth_error: 'crit',
  no_data: 'unknown', not_collected: 'unknown', unsupported: 'unknown', not_configured: 'unknown', unknown: 'unknown',
  fixture: 'info', info: 'info', stopped: 'unknown',
};

/** @param {string} state @param {string} [label] */
export function statusDot(state, label) {
  const tone = TONE[/** @type {keyof typeof TONE} */ (state)] || 'unknown';
  const text = label || STATE_LABEL[/** @type {keyof typeof STATE_LABEL} */ (state)] || state;
  return h('span', { class: `status status--${tone}` }, h('i', { 'aria-hidden': 'true' }), h('span', null, text));
}

/** @param {string} severity */
export function severityBadge(severity) {
  return h('span', { class: `sev sev--${severity}` }, SEVERITY_LABEL[/** @type {keyof typeof SEVERITY_LABEL} */ (severity)] || severity);
}

/**
 * @param {{ title: string, source?: string, updatedAt?: number|null, actions?: Node[], className?: string }} options
 * @param {...any} children
 */
export function panel({ title, source, updatedAt, actions = [], className = '' }, ...children) {
  return h('section', { class: `panel ${className}`.trim(), 'aria-label': title },
    h('header', { class: 'panel__head' },
      h('h2', { class: 'panel__title' }, title),
      h('div', { class: 'panel__meta' },
        source ? h('span', { class: 'panel__source' }, source) : null,
        updatedAt !== undefined ? freshness(updatedAt) : null,
        ...actions)),
    h('div', { class: 'panel__body' }, ...children));
}

/** @param {number|null|undefined} at */
export function freshness(at) {
  const el = h('time', { class: 'freshness', datetime: at ? new Date(at).toISOString() : null, dataset: { at: at ? String(at) : '' } }, ago(at));
  return el;
}

/** Atualiza os textos "há N" sem redesenhar a página. */
export function tickFreshness(root = document) {
  for (const el of root.querySelectorAll('time.freshness')) {
    const at = Number(/** @type {HTMLElement} */ (el).dataset.at);
    el.textContent = ago(at || null);
  }
}

/**
 * KPI com valor mono, estado, idade e origem (tooltip).
 * @param {{ label: string, metric?: any, value?: string, unit?: string, state?: string, hint?: string }} options
 */
export function kpi({ label, metric, value, unit, state, hint }) {
  const shown = metric ? metricValue(metric) : { value: value ?? '—', unit: unit ?? '' };
  const metricState = state || metric?.state || 'unknown';
  const title = metric
    ? `${metric.name || label}\nChave: ${metric.key}${metric.derived === 'complement' ? '\nCalculado: 100 − valor da chave' : ''}\nEstado: ${STATE_LABEL[/** @type {keyof typeof STATE_LABEL} */ (metricState)] || metricState}${metric.last_clock ? `\nColetado: ${new Date(metric.last_clock).toLocaleString('pt-BR')}` : ''}${metric.error ? `\nErro: ${metric.error}` : ''}`
    : hint || label;
  return h('div', { class: `kpi kpi--${TONE[/** @type {keyof typeof TONE} */ (metricState)] || 'unknown'}`, title, tabindex: '0' },
    h('span', { class: 'kpi__label' }, label),
    h('span', { class: 'kpi__value' }, shown.value, shown.unit ? h('small', null, shown.unit) : null),
    h('span', { class: 'kpi__foot' },
      statusDot(metricState),
      metric?.last_clock ? freshness(metric.last_clock) : null));
}

/**
 * @param {{ columns: Array<{ key: string, label: string, align?: 'right', render?: (row: any) => any }>, rows: any[], empty: string, caption?: string }} options
 */
export function table({ columns, rows, empty, caption }) {
  if (!rows.length) return emptyState(empty);
  return h('div', { class: 'table-wrap' },
    h('table', { class: 'table' },
      caption ? h('caption', { class: 'sr-only' }, caption) : null,
      h('thead', null, h('tr', null, columns.map(column => h('th', { scope: 'col', class: column.align === 'right' ? 'num' : null }, column.label)))),
      h('tbody', null, rows.map(row => h('tr', null, columns.map(column => h('td', { class: column.align === 'right' ? 'num' : null },
        column.render ? column.render(row) : row[column.key] ?? '—')))))));
}

/** @param {string} message @param {string} [detail] */
export function emptyState(message, detail) {
  return h('div', { class: 'empty' }, h('p', null, message), detail ? h('p', { class: 'empty__detail' }, detail) : null);
}

/**
 * Faixa de integração: diferencia falha da fonte de falha da infraestrutura.
 * @param {any} meta
 * @param {string} sourceName
 */
export function integrationBanner(meta, sourceName = 'Zabbix') {
  if (!meta) return null;
  const state = meta.integration;
  if (meta.source === 'fixture' || state === 'fixture') {
    return h('div', { class: 'banner banner--info', role: 'note' }, icon('alert'), h('span', null, h('strong', null, 'DADOS DE TESTE. '), 'Esta tela usa fixtures locais. Nenhum valor representa a infraestrutura real.'));
  }
  if (state === 'not_configured') {
    return h('div', { class: 'banner banner--unknown', role: 'status' }, icon('link'), h('span', null, `${sourceName} não configurado. Nenhum dado é exibido até a integração ser autorizada e conectada.`));
  }
  if (state === 'auth_error') {
    return h('div', { class: 'banner banner--crit', role: 'alert' }, icon('alert'), h('span', null, `${sourceName} recusou o token do Command Center. Isto é uma falha da integração, não da infraestrutura monitorada.`));
  }
  if (meta.freshness === 'stale' || meta.freshness === 'expired' || state === 'unavailable' || state === 'degraded') {
    return h('div', { class: 'banner banner--stale', role: 'status' }, icon('clock'),
      h('span', null, `${sourceName} indisponível ou instável. `, meta.fetched_at ? `Exibindo a última leitura (${ago(meta.fetched_at)}). ` : 'Sem leitura anterior. ', 'Isto não indica falha da infraestrutura monitorada.'));
  }
  return null;
}

/** @param {string} text */
export function loading(text = 'Carregando…') {
  return h('div', { class: 'loading', role: 'status', 'aria-live': 'polite' }, h('span', { class: 'loading__bar', 'aria-hidden': 'true' }), text);
}

/** @param {Error} error */
export function errorState(error) {
  return h('div', { class: 'banner banner--crit', role: 'alert' }, icon('alert'), h('span', null, error.message || 'Falha ao carregar.'));
}

/**
 * Módulo planejado, ainda sem fonte conectada.
 * @param {{ phase: string, sources: string[], requires: string[] }} options
 */
export function plannedModule({ phase, sources, requires }) {
  return h('div', { class: 'planned' },
    statusDot('not_configured', 'Fonte não conectada'),
    h('p', { class: 'planned__phase' }, phase),
    h('div', { class: 'planned__cols' },
      h('div', null, h('h3', null, 'Fontes previstas'), h('ul', null, sources.map(item => h('li', null, item)))),
      h('div', null, h('h3', null, 'Depende de'), h('ul', null, requires.map(item => h('li', null, item))))),
    h('p', { class: 'planned__note' }, 'Nenhum indicador é exibido aqui até existir uma fonte real.'));
}

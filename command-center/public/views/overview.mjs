import { h, replace } from '../lib/dom.mjs';
import { api } from '../lib/api.mjs';
import { duration } from '../lib/format.mjs';
import { emptyState, errorState, integrationBanner, kpi, loading, panel, severityBadge, statusDot, table } from '../components/ui.mjs';

const SEV_ORDER = ['disaster', 'high', 'average', 'warning', 'information', 'not_classified'];

/** Estado geral derivado somente de dados reais; sem dados → desconhecido. */
function overallState(data, meta) {
  if (!data?.problems || meta?.parts?.problems?.error) return { state: 'unknown', label: 'Estado desconhecido' };
  const c = data.problems.counts;
  if (c.disaster || c.high) return { state: 'critical', label: 'Problemas críticos ativos' };
  if (c.average || c.warning) return { state: 'warning', label: 'Problemas que exigem atenção' };
  return { state: 'ok', label: 'Sem problemas relevantes ativos' };
}

/** @param {any} payload */
function draw(payload) {
  const { data, meta } = payload;
  const m = data.metrics || {};
  const overall = overallState(data, meta);
  const counts = data.problems?.counts;
  return [
    integrationBanner(meta.parts?.problems?.error ? meta.parts.problems : { ...meta, freshness: meta.parts?.problems?.freshness }),
    h('div', { class: `overall overall--${overall.state}` },
      statusDot(overall.state, overall.label),
      h('span', { class: 'overall__host' }, data.primary_host?.name ? `Host principal: ${data.primary_host.name}` : 'Host principal não identificado')),
    h('div', { class: 'kpi-grid' },
      kpi({ label: 'CPU', metric: m.cpu }),
      kpi({ label: 'Memória em uso', metric: m.memory_used_pct }),
      kpi({ label: 'Memória disponível', metric: m.memory_available }),
      kpi({ label: 'Disco raiz', metric: m.disk_root_used_pct }),
      kpi({ label: 'Load (1 min)', metric: m.load1 }),
      kpi({ label: 'Uptime', metric: m.uptime }),
      kpi({
        label: 'Hosts monitorados',
        value: data.hosts ? String(data.hosts.total) : '—',
        state: data.hosts ? (data.hosts.unavailable ? 'warning' : 'ok') : 'unknown',
        hint: data.hosts ? `${data.hosts.unavailable} com agente indisponível` : 'Leitura de hosts indisponível',
      }),
      kpi({
        label: 'Problemas ativos',
        value: data.problems ? String(data.problems.total) : '—',
        state: overall.state === 'critical' ? 'critical' : overall.state === 'warning' ? 'warning' : data.problems ? 'ok' : 'unknown',
        hint: 'Inclui problemas reconhecidos e suprimidos',
      })),
    h('div', { class: 'grid-2' },
      panel({ title: 'Problemas por severidade', source: 'Zabbix · problem.get', updatedAt: meta.parts?.problems?.fetched_at ?? null },
        counts
          ? h('ul', { class: 'sev-bars' }, SEV_ORDER.map(name => {
            const total = data.problems.total || 1;
            return h('li', null, severityBadge(name), h('span', { class: 'sev-bars__track' }, h('span', { class: `sev-bars__fill sev-fill--${name}`, style: null, dataset: { width: String(Math.round((counts[name] / total) * 100)) } })), h('span', { class: 'num' }, String(counts[name])));
          }))
          : emptyState('Contagem indisponível.', 'A consulta ao Zabbix não retornou dados.')),
      panel({ title: 'Problemas mais graves', source: 'Zabbix', updatedAt: meta.parts?.problems?.fetched_at ?? null },
        data.problems
          ? table({
            caption: 'Problemas mais graves',
            empty: 'Nenhum problema ativo.',
            rows: data.problems.top,
            columns: [
              { key: 'severity', label: 'Severidade', render: row => severityBadge(row.severity) },
              { key: 'name', label: 'Problema' },
              { key: 'host', label: 'Host', render: row => row.hosts.map(host => host.name).join(', ') || '—' },
              { key: 'duration_s', label: 'Duração', align: 'right', render: row => duration(row.duration_s) },
            ],
          })
          : emptyState('Lista indisponível.'))),
  ];
}

/** Aplica larguras das barras via CSSOM (CSP proíbe style inline em atributo). */
function applyBars(root) {
  for (const el of root.querySelectorAll('.sev-bars__fill')) {
    /** @type {HTMLElement} */ (el).style.width = `${/** @type {HTMLElement} */ (el).dataset.width}%`;
  }
}

/** @param {HTMLElement} root @param {{ stream: { subscribe: (fn: (payload: any) => void) => () => void } }} ctx */
export async function render(root, ctx) {
  replace(root, loading('Carregando visão geral…'));
  const show = (/** @type {any} */ payload) => {
    replace(root, ...draw(payload));
    applyBars(root);
  };
  try {
    show(await api('/api/v1/overview'));
  } catch (error) {
    replace(root, errorState(/** @type {Error} */ (error)));
  }
  return ctx.stream.subscribe(show);
}

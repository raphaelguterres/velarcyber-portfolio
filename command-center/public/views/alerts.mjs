import { h, replace } from '../lib/dom.mjs';
import { api } from '../lib/api.mjs';
import { dateTime, duration, SEVERITY_LABEL } from '../lib/format.mjs';
import { emptyState, errorState, integrationBanner, loading, panel, severityBadge, statusDot, table } from '../components/ui.mjs';

/** @param {HTMLElement} root */
export async function render(root) {
  const state = { min: 0, query: '', payload: /** @type {any} */ (null) };
  const results = h('div');
  const search = /** @type {HTMLInputElement} */ (h('input', { type: 'search', class: 'input', placeholder: 'Buscar problema ou host', 'aria-label': 'Buscar problema ou host' }));
  const severity = /** @type {HTMLSelectElement} */ (h('select', { class: 'input', 'aria-label': 'Severidade mínima' },
    Object.entries(SEVERITY_LABEL).map(([, label], level) => h('option', { value: String(level) }, `≥ ${label}`))));

  function draw() {
    const { payload } = state;
    if (!payload) return;
    const query = state.query.toLowerCase();
    const items = (payload.data?.items || []).filter((/** @type {any} */ item) => item.severity_level >= state.min
      && (!query || item.name.toLowerCase().includes(query) || item.hosts.some((/** @type {any} */ host) => host.name.toLowerCase().includes(query))));
    replace(results, integrationBanner(payload.meta),
      payload.data
        ? table({
          caption: 'Problemas ativos',
          empty: 'Nenhum problema ativo com estes filtros.',
          rows: items,
          columns: [
            { key: 'severity', label: 'Severidade', render: row => severityBadge(row.severity) },
            { key: 'name', label: 'Problema' },
            { key: 'hosts', label: 'Host', render: row => row.hosts.map((/** @type {any} */ host) => host.name).join(', ') || '—' },
            { key: 'started_at', label: 'Início', render: row => dateTime(row.started_at) },
            { key: 'duration_s', label: 'Duração', align: 'right', render: row => duration(row.duration_s) },
            { key: 'acknowledged', label: 'Estado', render: row => (row.suppressed ? statusDot('unknown', 'Suprimido') : row.acknowledged ? statusDot('info', 'Reconhecido') : statusDot('warning', 'Aberto')) },
            { key: 'origin', label: 'Origem', render: row => row.origin },
          ],
        })
        : emptyState('Lista de problemas indisponível.'),
      payload.data?.limited ? h('p', { class: 'note' }, 'Exibindo os 200 problemas mais recentes. Use os filtros.') : null);
  }

  async function load() {
    try {
      state.payload = await api('/api/v1/problems');
      draw();
    } catch (error) {
      replace(results, errorState(/** @type {Error} */ (error)));
    }
  }

  search.addEventListener('input', () => { state.query = search.value.trim(); draw(); });
  severity.addEventListener('change', () => { state.min = Number(severity.value); draw(); });
  replace(root, panel({ title: 'Problemas ativos', source: 'Zabbix · problem.get', actions: [severity, search] }, results));
  replace(results, loading('Carregando problemas…'));
  await load();
  const timer = setInterval(load, 60_000);
  return () => clearInterval(timer);
}

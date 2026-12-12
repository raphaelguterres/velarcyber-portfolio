import { h, replace } from '../lib/dom.mjs';
import { api } from '../lib/api.mjs';
import { dateTime, duration } from '../lib/format.mjs';
import { errorState, loading, panel, statusDot, table } from '../components/ui.mjs';

/** @param {HTMLElement} root */
export async function render(root) {
  replace(root, loading('Carregando estado do backend…'));
  let payload;
  try {
    payload = await api('/api/v1/admin/integrations');
  } catch (error) {
    replace(root, errorState(/** @type {Error} */ (error)));
    return;
  }
  const d = payload.data;
  const timing = Object.entries(d.metrics.timing || {}).map(([name, value]) => ({ name, ...value }));
  replace(root,
    h('div', { class: 'grid-2' },
      panel({ title: 'Backend', source: 'Command Center', updatedAt: payload.meta.generated_at },
        h('dl', { class: 'facts' },
          h('dt', null, 'Versão'), h('dd', { class: 'mono' }, d.version),
          h('dt', null, 'Ambiente'), h('dd', null, d.environment === 'production' ? 'Produção' : 'Desenvolvimento'),
          h('dt', null, 'Node.js'), h('dd', { class: 'mono' }, d.node),
          h('dt', null, 'Em execução desde'), h('dd', null, `${dateTime(d.started_at)} (${duration(d.metrics.uptime_s)})`),
          h('dt', null, 'Memória (RSS)'), h('dd', { class: 'mono' }, `${(d.metrics.memory_rss_bytes / 1048576).toFixed(1)} MiB`),
          h('dt', null, 'Sessões / conexões ao vivo'), h('dd', { class: 'mono' }, `${d.sessions} / ${d.streams}`))),
      panel({ title: 'Integrações', source: 'Command Center' },
        table({
          caption: 'Integrações',
          empty: 'Nenhuma integração.',
          rows: d.integrations,
          columns: [
            { key: 'state', label: 'Estado', render: row => statusDot(row.state) },
            { key: 'name', label: 'Fonte' },
            { key: 'breaker', label: 'Circuito', render: row => row.breaker || '—' },
            { key: 'lastSuccessAt', label: 'Último sucesso', render: row => dateTime(row.lastSuccessAt) },
            { key: 'lastError', label: 'Último erro', render: row => row.lastError || '—' },
          ],
        }))),
    panel({ title: 'Tempos de resposta', source: 'Métricas internas (últimas 200 amostras)' },
      table({
        caption: 'Tempos de resposta',
        empty: 'Ainda sem amostras.',
        rows: timing,
        columns: [
          { key: 'name', label: 'Operação', render: row => h('code', null, row.name) },
          { key: 'count', label: 'Amostras', align: 'right' },
          { key: 'p50', label: 'p50 (ms)', align: 'right', render: row => (row.p50 === null ? '—' : row.p50.toFixed(1)) },
          { key: 'p95', label: 'p95 (ms)', align: 'right', render: row => (row.p95 === null ? '—' : row.p95.toFixed(1)) },
        ],
      })));
}

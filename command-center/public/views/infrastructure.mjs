import { h, replace } from '../lib/dom.mjs';
import { api } from '../lib/api.mjs';
import { metricValue, STATE_LABEL } from '../lib/format.mjs';
import { emptyState, errorState, freshness, integrationBanner, loading, panel, statusDot, table } from '../components/ui.mjs';

const LABELS = {
  cpu: 'CPU',
  load1: 'Load average (1 min)',
  memory_used_pct: 'Memória em uso',
  memory_available: 'Memória disponível',
  disk_root_used_pct: 'Disco raiz em uso',
  uptime: 'Uptime',
};

/** @param {HTMLElement} root */
export async function render(root) {
  replace(root, loading('Carregando hosts…'));
  let hosts;
  try {
    hosts = await api('/api/v1/hosts');
  } catch (error) {
    replace(root, errorState(/** @type {Error} */ (error)));
    return;
  }
  const items = hosts.data?.items || [];
  const hostPanel = panel({ title: 'Hosts monitorados', source: 'Zabbix · host.get', updatedAt: hosts.meta?.fetched_at ?? null },
    hosts.data
      ? table({
        caption: 'Hosts monitorados',
        empty: 'Nenhum host no escopo configurado.',
        rows: items,
        columns: [
          { key: 'agent', label: 'Agente', render: row => statusDot(row.agent) },
          { key: 'name', label: 'Nome' },
          { key: 'host', label: 'Nome técnico' },
          { key: 'monitored', label: 'Monitorado', render: row => (row.monitored ? 'Sim' : 'Não') },
        ],
      })
      : emptyState('Lista de hosts indisponível.'));
  const metricsRoot = h('div', null, items.length ? loading('Carregando métricas…') : null);
  replace(root, integrationBanner(hosts.meta), hostPanel, metricsRoot);
  if (!items.length) return;

  const host = items[0];
  try {
    const result = await api(`/api/v1/hosts/${encodeURIComponent(host.id)}/metrics`);
    const metrics = result.data?.metrics || {};
    replace(metricsRoot, integrationBanner(result.meta), panel({
      title: `Métricas atuais · ${host.name}`,
      source: 'Zabbix · item.get',
      updatedAt: result.meta?.fetched_at ?? null,
    }, table({
      caption: 'Métricas atuais',
      empty: 'Nenhuma métrica.',
      rows: Object.entries(metrics).map(([name, metric]) => ({ name, ...metric })),
      columns: [
        { key: 'state', label: 'Estado', render: row => statusDot(row.state) },
        { key: 'name', label: 'Métrica', render: row => LABELS[/** @type {keyof typeof LABELS} */ (row.name)] || row.name },
        { key: 'value', label: 'Valor', align: 'right', render: row => {
          const shown = metricValue(row);
          return h('span', { class: 'mono' }, `${shown.value}${shown.unit ? ` ${shown.unit}` : ''}`);
        } },
        { key: 'last_clock', label: 'Coleta', render: row => (row.last_clock ? freshness(row.last_clock) : STATE_LABEL[/** @type {keyof typeof STATE_LABEL} */ (row.state)] || '—') },
        { key: 'key', label: 'Chave Zabbix', render: row => h('code', null, row.key) },
      ],
    }), h('p', { class: 'note' }, 'Histórico e tendências por intervalo entram na Fase 3, junto com os limites das triggers.')));
  } catch (error) {
    replace(metricsRoot, errorState(/** @type {Error} */ (error)));
  }
}

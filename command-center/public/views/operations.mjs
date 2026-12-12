// Docker & Serviços, Operações de segurança e Backup & Recuperação.
// Os três módulos leem /api/v1/operations (itens que o Zabbix já coleta) e mostram
// explicitamente o que ainda não é medido, sem números inventados.

import { h, replace } from '../lib/dom.mjs';
import { api } from '../lib/api.mjs';
import { dateTime, duration } from '../lib/format.mjs';
import { emptyState, errorState, freshness, integrationBanner, kpi, loading, panel, statusDot, table } from '../components/ui.mjs';

const SOURCE = 'Zabbix · item.get';

/** @param {HTMLElement} root @param {(data: any, meta: any) => Node[]} build */
async function load(root, build) {
  replace(root, loading('Carregando itens do Zabbix…'));
  let result;
  try {
    result = await api('/api/v1/operations');
  } catch (error) {
    replace(root, errorState(/** @type {Error} */ (error)));
    return;
  }
  if (!result.data) {
    replace(root, integrationBanner(result.meta), emptyState('Dados indisponíveis.', 'A consulta ao Zabbix falhou. Isto não indica falha da infraestrutura monitorada.'));
    return;
  }
  replace(root, integrationBanner(result.meta), ...build(result.data, result.meta));
}

/** @param {string} status @param {string|null} [label] */
const dot = (status, label) => statusDot(status, label || undefined);

/** @param {{ collected_at: number|null, freshness: string }} row */
const collected = row => (row.collected_at ? freshness(row.collected_at) : dot(row.freshness));

/** @param {string[]} items @param {string} title */
function gaps(title, items) {
  return h('div', { class: 'planned' },
    dot('not_collected', title),
    h('ul', null, items.map(item => h('li', null, item))),
    h('p', { class: 'planned__note' }, 'Esses indicadores não aparecem até existir uma fonte real.'));
}

/** @param {any} value */
const count = value => (value === null || value === undefined ? '—' : String(value));

/** @param {HTMLElement} root */
export function renderServices(root) {
  return load(root, (data, meta) => {
    const { docker, services } = data;
    const t = docker.totals;
    const stopped = docker.containers.filter((/** @type {any} */ c) => c.status === 'stopped').length;
    return [
      h('div', { class: 'kpi-grid' },
        kpi({ label: 'Contêineres', value: count(t.total), state: t.freshness, hint: 'velar.docker.total' }),
        kpi({ label: 'Em execução', value: count(t.running), state: t.freshness, hint: 'velar.docker.running' }),
        kpi({ label: 'Healthcheck com falha', value: count(t.unhealthy), state: t.unhealthy > 0 ? 'critical' : t.freshness, hint: 'velar.docker.unhealthy' }),
        kpi({ label: 'Parados', value: docker.containers.length ? String(stopped) : '—', state: docker.containers.length ? 'info' : 'not_collected', hint: 'Contêineres com estado diferente de running' })),
      panel({ title: 'Contêineres', source: `${SOURCE} · velar.docker.*`, updatedAt: t.collected_at ?? meta.fetched_at },
        table({
          caption: 'Contêineres Docker',
          empty: 'Nenhum contêiner descoberto pelo coletor.',
          rows: docker.containers,
          columns: [
            { key: 'status', label: 'Estado', render: row => dot(row.status, row.status === 'stopped' ? 'Parado' : null) },
            { key: 'name', label: 'Contêiner', render: row => h('code', null, row.name) },
            { key: 'state', label: 'Docker', render: row => row.state ?? '—' },
            { key: 'health', label: 'Healthcheck', render: row => (row.health === 'not reported' ? 'sem healthcheck' : row.health ?? '—') },
            { key: 'collected_at', label: 'Coleta', render: collected },
          ],
        }),
        stopped ? h('p', { class: 'note' }, 'Contêineres parados continuam na descoberta do Zabbix. Se forem sobras de versões antigas, remova-os da VPS para limpar esta lista.') : null),
      panel({ title: 'Serviços systemd', source: `${SOURCE} · systemd.unit.info`, updatedAt: meta.fetched_at },
        table({
          caption: 'Serviços systemd',
          empty: 'Nenhum serviço monitorado.',
          rows: services,
          columns: [
            { key: 'status', label: 'Estado', render: row => dot(row.status) },
            { key: 'unit', label: 'Unidade', render: row => h('code', null, row.unit) },
            { key: 'property', label: 'Propriedade', render: row => (row.property === 'Result' ? 'Resultado da última execução' : 'Ativo') },
            { key: 'value', label: 'Valor', render: row => row.value ?? '—' },
            { key: 'collected_at', label: 'Coleta', render: collected },
          ],
        })),
      panel({ title: 'Ainda não medido', source: 'Coletor Docker atual' }, gaps('Fora do coletor atual', docker.not_collected.map((/** @type {string} */ item) => `${item} por contêiner`))),
    ];
  });
}

/** @param {HTMLElement} root */
export function renderSecurity(root) {
  return load(root, (data, meta) => {
    const { wazuh_agent: agent, controls, not_connected: missing } = data.security;
    return [
      h('div', { class: 'kpi-grid' },
        kpi({ label: 'Agente Wazuh', value: agent.connection ?? '—', state: agent.status, hint: 'velar.wazuh.status' }),
        kpi({ label: 'Serviço do agente', value: agent.service ?? '—', state: agent.status === 'critical' && agent.service !== 'active' ? 'critical' : agent.freshness, hint: 'velar.wazuh.service' }),
        kpi({ label: 'Última confirmação da central', value: agent.last_ack_age_s === null ? '—' : duration(agent.last_ack_age_s), state: agent.freshness, hint: 'velar.wazuh.last_ack_age (segundos desde o último ACK)' })),
      panel({ title: 'Controles de segurança da VPS', source: `${SOURCE} · systemd.unit.info`, updatedAt: meta.fetched_at },
        table({
          caption: 'Controles de segurança',
          empty: 'Nenhum controle monitorado.',
          rows: controls,
          columns: [
            { key: 'status', label: 'Estado', render: row => dot(row.status) },
            { key: 'unit', label: 'Unidade', render: row => h('code', null, row.unit) },
            { key: 'value', label: 'Valor', render: row => row.value ?? '—' },
            { key: 'collected_at', label: 'Coleta', render: row => (row.collected_at ? freshness(row.collected_at) : '—') },
          ],
        })),
      panel({ title: 'Eventos de segurança', source: 'API do Wazuh · não conectada' }, gaps('Fonte não conectada', missing),
        h('p', { class: 'note' }, 'Depende de uma regra NetBird da VPS para a API da central Wazuh e de um usuário de API somente leitura.')),
    ];
  });
}

/** @param {HTMLElement} root */
export function renderBackup(root) {
  return load(root, (data, meta) => {
    const b = data.backups;
    const row = (/** @type {string} */ label, /** @type {any} */ item, /** @type {string} */ key) => ({ label, key, ...item });
    return [
      h('div', { class: 'kpi-grid' },
        kpi({ label: 'Backup local', value: b.local.reported ?? '—', state: b.local.status, hint: 'velar.backup.local.status' }),
        kpi({ label: 'Cópia externa (B2)', value: b.b2.reported ?? '—', state: b.b2.status, hint: 'velar.backup.b2.status' }),
        kpi({ label: 'Backup do Zabbix', value: b.zabbix.reported ?? '—', state: b.zabbix.status, hint: 'velar.backup.zabbix.status' })),
      panel({ title: 'Execuções', source: `${SOURCE} · velar.backup.*`, updatedAt: meta.fetched_at },
        table({
          caption: 'Backups',
          empty: 'Nenhum backup publicado no Zabbix.',
          rows: [row('Local', b.local, 'local'), row('B2 (externo)', b.b2, 'b2')],
          columns: [
            { key: 'status', label: 'Estado', render: r => dot(r.status) },
            { key: 'label', label: 'Destino' },
            { key: 'reported', label: 'Coletor informa', render: r => r.reported ?? '—' },
            { key: 'last_success', label: 'Último sucesso', render: r => (r.last_success ? dateTime(r.last_success) : '—') },
            { key: 'age_s', label: 'Idade', align: 'right', render: r => h('span', { class: 'mono' }, r.age_s === null ? '—' : duration(r.age_s)) },
            { key: 'collected_at', label: 'Coleta', render: collected },
          ],
        }),
        h('p', { class: 'note' }, 'O estado vem do coletor de backups da VPS. Os limites de idade são os das triggers do Zabbix; este painel não define limites próprios.')),
      panel({ title: 'Recuperação', source: b.integrity_check?.status === 'not_collected' ? 'Sem fonte' : 'Zabbix · restic check' },
        table({
          caption: 'Verificações de recuperação',
          empty: '',
          rows: [
            { label: 'Integridade do repositório (restic check)', ...b.integrity_check },
            { label: 'Último teste de restauração', ...b.restore_test },
          ],
          columns: [
            { key: 'status', label: 'Estado', render: r => dot(r.status) },
            { key: 'label', label: 'Verificação' },
            { key: 'reason', label: 'Situação' },
          ],
        })),
    ];
  });
}

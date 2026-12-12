import { readFile, stat } from 'node:fs/promises';
import { resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { vpsConfigured, vpsSummary } from './vps-source.mjs';

const root = fileURLToPath(new URL('../', import.meta.url));
const roadmapPath = process.env.OFFICE_ROADMAP || resolve(root, 'docs/ROADMAP.md');
const dockerPath = process.env.OFFICE_DOCKER || '/run/velar-zabbix-docker/snapshot.json';
const backupPath = process.env.OFFICE_BACKUP || '/run/velar-zabbix-backups/snapshot.json';
const zabbixUrl = process.env.OFFICE_ZABBIX_URL;
const zabbixToken = process.env.OFFICE_ZABBIX_TOKEN;
const hostId = process.env.OFFICE_ZABBIX_HOST_ID;
const hour = 3_600_000;
const severity = ['Não classificada', 'Informação', 'Aviso', 'Média', 'Alta', 'Desastre'];
const backupLabels = [['local', 'Backup local'], ['b2', 'Cópia externa · B2'], ['zabbix', 'Banco do Zabbix']];

export const areas = ['site', 'infra', 'backup', 'alerts', 'apps', 'project'];

function fixedSource(source, status, headline, items = [], observedAt = null) {
  return { source, status, headline, items, observedAt };
}

function unavailable(source, headline) {
  return fixedSource(source, 'unknown', headline);
}

function fresh(timestamp, maxAge, now) {
  return Number.isSafeInteger(timestamp) && timestamp > 0
    && now - timestamp >= -5000 && now - timestamp <= maxAge;
}

function validCount(value) {
  return Number.isSafeInteger(value) && value >= 0;
}

function aggregate(source, status, headline, items, at) {
  return { ...fixedSource(source, status, headline, items, at), aggregate: true };
}

function aggregateDocker(data, now) {
  const source = 'VPS · totais do coletor Docker';
  if (!data || !fresh(data.at * 1000, 180_000, now)
    || ![data.total, data.running, data.unhealthy].every(validCount)
    || data.running > data.total || data.unhealthy > data.total) {
    return unavailable(source, 'Coleta ausente ou vencida');
  }
  const { total, running, unhealthy } = data;
  const counts = [['total', 'Total de contêineres', total], ['running', 'Em execução', running],
    ['unhealthy', 'Reportando falha de saúde', unhealthy]];
  const items = counts.map(([key, label, count]) => ({
    key, label, count, detail: String(count), status: key === 'unhealthy' && count > 0 ? 'warning' : 'info',
  }));
  return aggregate(source, unhealthy ? 'warning' : 'ok', `${running} de ${total} em execução`, items, data.at * 1000);
}

function aggregateBackups(data, now) {
  const source = 'VPS · datas dos backups';
  const snapshotAt = data?.at * 1000;
  const zabbixAt = data?.zabbixAt * 1000;
  const snapshotFresh = fresh(snapshotAt, 1_200_000, now);
  const zabbixFresh = fresh(zabbixAt, 180_000, now);
  if (!snapshotFresh && !zabbixFresh) return unavailable(source, 'Coleta ausente ou vencida');
  const items = backupLabels.map(([key, label]) => {
    const at = key === 'zabbix' ? zabbixFresh && zabbixAt : snapshotFresh && snapshotAt;
    const stamp = data[key] * 1000;
    const time = at && fresh(stamp, Infinity, now) ? stamp : null;
    const status = time === null ? 'unknown' : now - time > 36 * hour ? 'warning' : 'ok';
    const detail = { unknown: 'Data indisponível', warning: 'Último sucesso há mais de 36 h', ok: 'Último sucesso dentro de 36 h' }[status];
    return { key, label, status, time, detail, observedAt: at || null };
  });
  const status = items.some(item => item.status === 'warning') ? 'warning'
    : items.some(item => item.status === 'unknown') ? 'unknown' : 'ok';
  const headlines = { ok: 'Cópias dentro do prazo', warning: 'Cópias exigem atenção', unknown: 'Datas parcialmente disponíveis' };
  return aggregate(source, status, headlines[status], items, Math.max(snapshotFresh ? snapshotAt : 0, zabbixFresh ? zabbixAt : 0));
}

function aggregateAlerts(data, now) {
  const source = 'VPS · Zabbix, infraestrutura e HTTPS público';
  if (!data || !fresh(data.at * 1000, 180_000, now) || !Array.isArray(data.counts)
    || data.counts.length !== severity.length || !data.counts.every(validCount)) {
    return unavailable(source, 'Coleta ausente ou vencida');
  }
  const items = severity.map((label, key) => {
    const count = data.counts[key];
    return { key, label, count, detail: String(count), status: count ? 'warning' : 'info' };
  });
  const total = data.counts.reduce((sum, value) => sum + value, 0);
  const headline = total ? `${total} ${total === 1 ? 'alerta aberto' : 'alertas abertos'}` : 'Sem alertas abertos';
  return aggregate(source, total ? 'warning' : 'ok', headline, items, data.at * 1000);
}

async function snapshot(path, maxAge) {
  const info = await stat(path);
  if (info.size > 1_000_000) throw new Error('Arquivo excede o limite');
  const data = JSON.parse(await readFile(path, 'utf8'));
  const observedAt = data.collected_at === undefined ? Math.floor(info.mtimeMs) : data.collected_at * 1000;
  const age = Date.now() - observedAt;
  if (!Number.isFinite(age) || age < -5000 || age > maxAge) throw new Error('Coleta vencida');
  return { data, observedAt };
}

const pages = [
  ['Página inicial', 'https://velarcyber.com/', '<title>VELAR — Segurança com método</title>'],
  ['Relatório demonstrativo', 'https://velarcyber.com/exemplo-relatorio.html', '<title>VELAR | Relatório demonstrativo</title>'],
];

async function checkPage([name, url, marker]) {
  try {
    const start = performance.now();
    const response = await fetch(url, { redirect: 'manual', signal: AbortSignal.timeout(8000) });
    let status = 'warning';
    if (response.status === 200 && response.body) {
      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let html = '';
      try {
        while (html.length < 32_768) {
          const { value, done } = await reader.read();
          if (done) break;
          html += decoder.decode(value, { stream: true });
          if (html.includes(marker)) {
            status = 'ok';
            break;
          }
        }
      } finally {
        await reader.cancel().catch(() => {});
      }
    } else {
      await response.body?.cancel();
    }
    const markerMissing = response.status === 200 && status === 'warning' ? ' · título esperado ausente' : '';
    return { key: name, label: name, detail: `HTTP ${response.status} · ${Math.round(performance.now() - start)} ms${markerMissing}`, status };
  } catch {
    return { key: name, label: name, detail: 'A consulta HTTPS a partir deste host não retornou uma leitura.', status: 'unknown' };
  }
}

async function site() {
  const items = await Promise.all(pages.map(checkPage));
  const status = items.some(item => item.status === 'warning') ? 'warning'
    : items.some(item => item.status === 'unknown') ? 'unknown' : 'ok';
  const headlines = { ok: 'Páginas respondendo', warning: 'Verificação com falha', unknown: 'Verificação inconclusiva' };
  return fixedSource('Sonda HTTPS da VELAR', status, headlines[status], items, Date.now());
}

async function infra() {
  const source = 'Snapshot Docker · coletor da VPS';
  try {
    const { data, observedAt } = await snapshot(dockerPath, 180_000);
    if (!data.containers || typeof data.containers !== 'object' || Array.isArray(data.containers)) throw new Error();
    const containers = Object.entries(data.containers).sort(([a], [b]) => a.localeCompare(b));
    const items = containers.map(([key, container], index) => {
      const state = { running: 'Em execução', exited: 'Parado', created: 'Criado', paused: 'Pausado', restarting: 'Reiniciando', dead: 'Falha' }[container.state] || 'Estado desconhecido';
      const health = { healthy: 'saudável', unhealthy: 'não saudável', starting: 'inicializando' }[container.health] || 'saúde não informada';
      const status = container.health === 'unhealthy' || ['dead', 'restarting'].includes(container.state) ? 'warning'
        : container.state === 'running' ? 'ok' : 'info';
      return { key, label: `Contêiner ${index + 1}`, detail: `${state} · ${health}`, status };
    });
    const running = containers.filter(([, container]) => container.state === 'running').length;
    const warning = items.some(item => item.status === 'warning');
    return fixedSource(source, warning ? 'warning' : 'ok', `${running} de ${items.length} em execução`, items, observedAt);
  } catch {
    return unavailable(source, 'Coleta ausente ou vencida');
  }
}

async function backup() {
  const source = 'Snapshot de backups · coletor da VPS';
  try {
    const { data, observedAt } = await snapshot(backupPath, 1_200_000);
    const items = backupLabels.map(([key, label]) => {
      const record = data[key] || {};
      const lastSuccess = Number.isFinite(record.last_success) && record.last_success > 0
        ? record.last_success * 1000 : null;
      const age = lastSuccess === null ? null : Date.now() - lastSuccess;
      const flagged = age > 36 * hour || ['stale', 'atrasado', 'sem_backup', 'sem_cobertura'].includes(record.status);
      const valid = key === 'zabbix' || age !== null && age >= 0;
      const status = flagged ? 'warning' : record.status === 'ok' && valid ? 'ok' : 'unknown';
      const detail = {
        stale: 'Cópia vencida', atrasado: 'Cópia vencida', sem_backup: 'Cópia ausente',
        sem_cobertura: 'Cobertura ausente', unknown: 'Leitura indisponível',
      }[record.status] || (status === 'ok' ? 'Cópia dentro do prazo'
        : status === 'warning' ? 'Cópia vencida' : 'Leitura indisponível');
      return { key, label, detail, status, time: age >= 0 ? lastSuccess : null };
    });
    const status = items.some(item => item.status === 'warning') ? 'warning'
      : items.some(item => item.status === 'unknown') ? 'unknown' : 'ok';
    const headlines = { ok: 'Cópias dentro do prazo', warning: 'Cópias exigem atenção', unknown: 'Cobertura parcial ou ausente' };
    return fixedSource(source, status, headlines[status], items, observedAt);
  } catch {
    return unavailable(source, 'Coleta ausente ou vencida');
  }
}

async function alerts() {
  const source = 'Zabbix · problemas e recuperações';
  if (!(zabbixUrl && zabbixToken && /^\d+$/.test(hostId || ''))) {
    return unavailable(source, 'API de alertas não conectada');
  }
  try {
    const response = await fetch(zabbixUrl, {
      method: 'POST',
      redirect: 'error',
      headers: { 'Content-Type': 'application/json-rpc', Authorization: `Bearer ${zabbixToken}` },
      body: JSON.stringify({
        jsonrpc: '2.0', id: 1, method: 'problem.get',
        params: {
          output: ['eventid', 'clock', 'severity', 'r_eventid', 'r_clock'],
          hostids: [hostId], recent: true, sortfield: ['eventid'], sortorder: 'DESC', limit: 100,
        },
      }),
      signal: AbortSignal.timeout(5000),
    });
    const payload = await response.json();
    if (!response.ok || !Array.isArray(payload.result)) throw new Error();
    const items = payload.result.map(event => {
      if (!/^\d+$/.test(event.eventid) || !/^\d+$/.test(event.r_eventid)) throw new Error();
      const recovered = event.r_eventid !== '0';
      const time = Number(recovered ? event.r_clock : event.clock) * 1000;
      return { key: event.eventid, label: `Alerta #${event.eventid}`, detail: severity[Number(event.severity)] || severity[0],
        status: recovered ? 'ok' : 'warning', time: Number.isFinite(time) && time > 0 ? time : null };
    });
    const open = items.filter(item => item.status === 'warning').length;
    const limited = items.length === 100;
    const status = open ? 'warning' : limited ? 'unknown' : 'ok';
    const headline = open ? `${open} ${open === 1 ? 'alerta aberto' : 'alertas abertos'}${limited ? ' na amostra' : ''}`
      : limited ? 'Amostra de alertas limitada' : 'Sem alertas abertos';
    return fixedSource(source, status, headline, items, Date.now());
  } catch {
    return unavailable(source, 'Consulta ao Zabbix indisponível');
  }
}

async function roadmap() {
  const source = 'Roadmap de segurança · Markdown';
  try {
    const text = await readFile(roadmapPath, 'utf8');
    const mtime = (await stat(roadmapPath)).mtimeMs;
    const sections = [];
    const evidence = Object.fromEntries(areas.map(id => [id, []]));
    let section;
    for (const line of text.split(/\r?\n/)) {
      const entry = line.match(/^\s*-\s+<!-- office:([a-z]+) (\d{4}-\d{2}-\d{2}) -->\s+(.+)$/);
      if (entry && Object.hasOwn(evidence, entry[1])) {
        evidence[entry[1]].push({ date: entry[2], text: entry[3].trim() });
        continue;
      }
      const heading = line.match(/^## Phase (\d+)\s*·\s*(.+)$/i);
      if (heading) {
        section = { phase: heading[1], title: heading[2], items: [] };
        sections.push(section);
      } else if (line.startsWith('## ')) {
        section = null;
      }
      const task = section && line.match(/^\s*[-*+]\s+(?:\[([ xX])\]\s+)?(.+)$/);
      if (task) {
        const label = task[2].replace(/\[([^\]]+)\]\([^)]+\)/g, '$1').replaceAll('\x60', '');
        const status = task[1]?.toLowerCase() === 'x' ? 'done' : task[1] === ' ' ? 'pending' : 'info';
        section.items.push({ key: `${section.phase}:${label}:${section.items.filter(item => item.label === label).length}`,
          label, detail: section.title, status });
      }
    }
    if (!sections.length) throw new Error();
    const items = sections.flatMap(value => value.items);
    const pending = items.filter(item => item.status === 'pending').length;
    const app = sections.find(value => value.phase === '06');
    const openApps = app?.items.filter(item => item.status === 'pending').length || 0;
    return {
      evidence,
      project: fixedSource(source, pending ? 'pending' : 'info',
        `${pending} ${pending === 1 ? 'pendência marcada' : 'pendências marcadas'}`, items, mtime),
      apps: app ? fixedSource(source, openApps ? 'pending' : 'info',
        openApps ? `${openApps} ${openApps === 1 ? 'validação pendente' : 'validações pendentes'}` : 'Acompanhamento documental', app.items, mtime)
        : unavailable(source, 'Seção de aplicações ausente'),
    };
  } catch {
    return { evidence: {}, project: unavailable(source, 'Roadmap indisponível'), apps: unavailable(source, 'Roadmap indisponível') };
  }
}

let network;
let networkAt = 0;
export async function collect() {
  const remote = vpsConfigured ? vpsSummary() : null;
  if (Date.now() - networkAt >= 60_000) {
    networkAt = Date.now();
    network = Promise.all([site(), remote ? null : alerts()]);
  }
  const [[siteState, alertState], infraState, backupState, roadmapStates] = await Promise.all([
    network, remote ? aggregateDocker(remote.docker, remote.now) : infra(),
    remote ? aggregateBackups(remote.backups, remote.now) : backup(), roadmap(),
  ]);
  const { evidence, ...documented } = roadmapStates;
  return Object.fromEntries(Object.entries({
    site: siteState, infra: infraState, backup: backupState,
    alerts: remote ? aggregateAlerts(remote.alerts, remote.now) : alertState, ...documented,
  }).map(([id, state]) => [id, { ...state, evidence: evidence[id] || [] }]));
}

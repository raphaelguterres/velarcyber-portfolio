import { createScene, project, sceneSize, stations } from './scene.js';
import { createCamera } from './camera.js';
import { incidentDuration } from './avatar-motion.js';
import { createIncidentTracker, currentVisit } from './incidents.js';
import { renderDaily } from './daily-view.js';

const select = id => document.getElementById(id);
const canvas = select('scene');
const viewport = select('viewport');
const search = select('feed-search');
const statusFilter = select('feed-status');
const pauseButton = select('pause-feed');
const motionButton = select('avatar-motion');
const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');
const drawScene = createScene(canvas, placeBubble);
const byId = Object.fromEntries(stations.map(station => [station.id, station]));
const statusNames = { ok: 'Normal', warning: 'Atenção', unknown: 'Sem dados', pending: 'Pendente', info: 'Documentado', done: 'Concluído no roadmap' };
const timeZone = 'America/Sao_Paulo';
const clock = new Intl.DateTimeFormat('pt-BR', { timeZone, timeStyle: 'medium' });
const stamp = new Intl.DateTimeFormat('pt-BR', { timeZone, dateStyle: 'short', timeStyle: 'medium' });
const views = new Map();
const bubbles = new Map();
const reactions = new Map();
const trackIncidents = createIncidentTracker();
const actions = {
  site: 'Conferindo a disponibilidade', infra: 'Conferindo os contêineres',
  backup: 'Conferindo as cópias', alerts: 'Conferindo os alertas',
  apps: 'Revisando as validações', project: 'Revisando o roadmap',
};
const bubbleActions = {
  site: 'Verificando HTTPS', infra: 'Conferindo Docker', backup: 'Conferindo cópias',
  alerts: 'Vigiando alertas', apps: 'Revendo validações', project: 'Revendo o roadmap',
};
const shiftKeys = new Map();
const shiftStates = ['warning', 'pending', 'unknown'];
let model = { stations: {}, history: [] };
let selected = null;
let hot = null;
let inspectionKey;
let inspectedArea;
let feedKey;
let lastFilterKey;
let recentTrigger;
let staleTimer;
let zoom = 1;
let paused;
let queuedEvents = 0;
let motion = true;
let reactionKey;
let reactionTimer;
let incident = null;
let incidentTimer;
let waiting = [];
const mapPanel = viewport.closest('.map-panel');

function updateScene() {
  drawScene(model.stations, selected, hot, reactions, zoom, motion, incident);
}

function nextIncident() {
  clearTimeout(incidentTimer);
  if (incident) views.get(visitTarget(incident)).hotspot.removeAttribute('data-visit-target');
  const next = waiting.shift();
  if (next) {
    const at = performance.now();
    incident = { ...next, at, until: at + incidentDuration };
    mapPanel.dataset.incident = incident.area;
    mapPanel.dataset.visit = incident.kind;
    views.get(visitTarget(incident)).hotspot.setAttribute('data-visit-target', '');
    incidentTimer = setTimeout(() => {
      nextIncident();
      renderAvatarActivity();
      updateScene();
    }, incidentDuration);
  } else {
    incident = null;
    mapPanel.removeAttribute('data-incident');
    mapPanel.removeAttribute('data-visit');
  }
}

function receiveIncidents(incoming) {
  waiting = waiting.map(item => currentVisit(item, model.stations)).filter(Boolean);
  for (const item of incoming) {
    const slot = waiting.findIndex(other => other.area === item.area && other.kind === item.kind);
    if (slot < 0) waiting.push(item);
    else {
      const byLabel = new Map([...waiting[slot].changes, ...item.changes].map(change => [change.label, change]));
      waiting[slot] = { ...item, changes: [...byLabel.values()] };
    }
  }
  if (incident) {
    const current = currentVisit(incident, model.stations);
    if (!current) nextIncident();
    else incident = current;
  } else if (waiting.length) {
    nextIncident();
  }
}

function visitTarget(visit) {
  return visit.kind === 'recovery' ? visit.area : 'alerts';
}

function areaName() {
  return incident.source === 'alerts' ? 'Plantão' : byId[incident.area].name;
}

function recoverySummary() {
  const reading = model.stations[incident.source];
  if (incident.source === 'alerts' && reading.aggregate) {
    const total = reading.items.reduce((sum, item) => sum + item.count, 0);
    return total ? `${total} ${total === 1 ? 'alerta segue aberto' : 'alertas seguem abertos'}` : 'Nenhum alerta aberto';
  }
  if (reading.status === 'warning') return 'Ainda há falhas na área';
  if (reading.status === 'unknown') return 'Cobertura parcial na área';
  if (incident.source === 'infra' && reading.aggregate) return 'Sem falhas de saúde na leitura';
  return 'Leitura normalizada';
}

const camera = createCamera(viewport, canvas, {
  minus: select('zoom-out'), plus: select('zoom-in'), reset: select('zoom-reset'), level: select('zoom-level'),
}, value => {
  for (const view of bubbles.values()) positionBubble(view);
  if (zoom === value) return;
  zoom = value;
  updateScene();
});

const viewLinks = document.querySelectorAll('nav a[href="#daily"], nav a[href="#escritorio"]');
const pageTitle = select('page-title');
const pageDesc = select('page-desc');
const officeTitle = pageTitle.textContent;
const officeDesc = pageDesc.textContent;
pageTitle.tabIndex = -1;

function showView(focusHeading = false) {
  if (location.hash === '#priority-screen') history.replaceState(history.state, '', '#daily');
  const daily = location.hash === '#daily';
  select('daily').hidden = !daily;
  select('escritorio').hidden = daily;
  pageTitle.textContent = daily ? 'Prioridades do dia' : officeTitle;
  pageDesc.textContent = daily ? 'Acompanhe a tarefa de hoje e a entrega que conta para o próximo marco.' : officeDesc;
  document.title = pageTitle.textContent + ' | VELAR';
  for (const link of viewLinks) {
    if (link.hash === (daily ? '#daily' : '#escritorio')) link.setAttribute('aria-current', 'page');
    else link.removeAttribute('aria-current');
  }
  if (focusHeading) {
    pageTitle.focus({ preventScroll: true });
    window.scrollTo(0, 0);
  }
}

function goToView(hash) {
  if (location.hash !== hash) history.pushState(null, '', hash);
  showView(true);
}

for (const link of viewLinks) {
  link.addEventListener('click', event => {
    if (event.button !== 0 || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    goToView(link.hash);
  });
}
window.addEventListener('hashchange', () => showView(true));

function el(tag, text, className) {
  const result = document.createElement(tag);
  if (text) result.textContent = text;
  if (className) result.className = className;
  return result;
}

function dot(status) {
  const result = el('i');
  result.dataset.status = status;
  result.setAttribute('aria-hidden', 'true');
  return result;
}

function positionBubble(view) {
  if (!view.anchor) return;
  const [x, y] = camera.point(...view.anchor);
  const position = `translate(${Math.round(x)}px, ${Math.round(y)}px)`;
  if (view.bubble.style.transform !== position) {
    view.bubble.style.transform = position;
    view.bubble.style.setProperty('--bubble-x', `${Math.round(x)}px`);
    view.bubble.style.setProperty('--bubble-y', `${Math.round(y)}px`);
  }
}

function placeBubble(id, x, y, walking, now, phase, partnerOnRight) {
  const view = bubbles.get(id);
  view.anchor = [x, y];
  positionBubble(view);
  const reaction = reactions.get(id);
  const active = reaction && now - reaction.at < 9500;
  let status = active ? reaction.status : model.stations[id]?.status || 'unknown';
  let action = walking && !active ? 'Em ronda' : bubbleActions[id];
  let detail = active ? reaction.change : status === 'unknown' ? 'Sem leitura' : '';
  const participant = incident && (id === incident.area || id === 'alerts');
  if (participant) {
    const area = areaName();
    if (incident.kind === 'recovery') {
      status = model.stations[incident.source].status;
      if (id === 'alerts') {
        const countsOnly = incident.changes[0].count !== undefined;
        action = phase === 'going' ? `Indo até ${area}` : phase === 'returning' ? 'Voltando a Alertas'
          : countsOnly ? 'Contagem em queda' : 'Recuperação confirmada';
        detail = incident.changes[0].text;
      } else {
        action = phase === 'going' ? 'Aguardando Alertas' : 'Aviso recebido';
        detail = recoverySummary();
      }
    } else if (id === 'alerts') {
      status = 'warning';
      action = phase === 'going' ? `Aguardando · ${area}` : `Aviso de ${area}`;
      detail = phase === 'going' ? 'Preparando a triagem' : 'Aviso recebido';
    } else {
      status = 'warning';
      action = phase === 'going' ? 'A caminho de Alertas' : phase === 'returning' ? 'Voltando à estação' : 'Informando Alertas';
      detail = incident.changes[0].text;
    }
  }
  const stage = participant ? phase || 'stationary' : '';
  const side = typeof partnerOnRight === 'boolean' ? (partnerOnRight ? 'left' : 'right') : '';
  const key = JSON.stringify([!!active, status, action, detail, stage, side]);
  if (key === view.key) return;
  view.key = key;
  view.bubble.dataset.status = status;
  view.bubble.toggleAttribute('data-active', Boolean(active));
  if (stage) view.bubble.dataset.incident = stage;
  else view.bubble.removeAttribute('data-incident');
  if (side) view.bubble.dataset.side = side;
  else view.bubble.removeAttribute('data-side');
  view.action.textContent = action;
  view.detail.textContent = detail;
  view.detail.hidden = !detail;
}

function icon(path) {
  const namespace = 'http://www.w3.org/2000/svg';
  const svg = document.createElementNS(namespace, 'svg');
  svg.setAttribute('viewBox', '0 0 24 24');
  svg.setAttribute('aria-hidden', 'true');
  const lines = document.createElementNS(namespace, 'path');
  lines.setAttribute('d', path);
  svg.append(lines);
  return svg;
}

function pick(id, trigger, toggle = true) {
  if (id && trigger) recentTrigger = trigger;
  selected = toggle && selected === id ? null : id;
  render();
  if (selected && trigger?.matches('.station, .hotspot, .shift-station') && matchMedia('(max-width: 790px)').matches) {
    select('activity-title').scrollIntoView({ block: 'nearest' });
  }
  if (!selected && trigger === select('clear')) recentTrigger?.focus();
}

function stepStation(delta) {
  const index = stations.findIndex(station => station.id === selected);
  const target = stations[(index + delta + stations.length) % stations.length];
  pick(target.id, null, false);
  if (camera.isZoomed()) camera.center(views.get(target.id).hotspot, false);
}

function openReminderStation(area) {
  goToView('#escritorio');
  pick(area, views.get(area).button, false);
  if (camera.isZoomed()) camera.center(views.get(area).hotspot, false);
  select('previous-station').focus();
}

function areaButton(station, className) {
  const button = el('button', null, className);
  button.dataset.station = station.id;
  button.type = 'button';
  button.setAttribute('aria-controls', 'inspection feed');
  button.addEventListener('click', () => pick(station.id, button));
  function highlight(value) {
    hot = value ? station.id : null;
    updateScene();
  }
  button.addEventListener('pointerenter', () => highlight(true));
  button.addEventListener('pointerleave', () => highlight(false));
  button.addEventListener('focus', () => highlight(true));
  button.addEventListener('blur', () => highlight(false));
  return button;
}

for (const station of stations) {
  const bubble = el('div', null, 'avatar-bubble');
  bubble.dataset.station = station.id;
  const speech = el('div', null, 'avatar-speech');
  const action = el('span', bubbleActions[station.id]);
  const detail = el('strong');
  detail.hidden = true;
  speech.append(action, detail);
  bubble.append(speech);
  select('avatar-bubbles').append(bubble);
  bubbles.set(station.id, { bubble, action, detail });

  const hotspot = areaButton(station, 'hotspot');
  const [x, y] = project(station.x + 66, station.y + 79);
  camera.register(hotspot, x / sceneSize.width, y / sceneSize.height);
  const marker = dot('unknown');
  hotspot.append(marker, el('span', station.name));
  select('hotspots').append(hotspot);

  const button = areaButton(station, 'station');
  button.style.setProperty('--area', station.color);
  const text = el('span');
  const current = el('small', station.role);
  text.append(el('strong', station.name), current);
  const state = dot('unknown');
  button.append(icon(station.icon), text, state);
  select('stations').append(button);
  views.set(station.id, { hotspot, marker, button, current, state });
}

function inspect() {
  select('inspection').hidden = !selected;
  const panel = select('inspection-content');
  select('clear').hidden = !selected;
  if (!selected) return;
  const reading = model.stations[selected];
  const documentary = selected === 'project' || selected === 'apps';
  const signature = JSON.stringify([selected, reading?.headline, reading?.items, reading?.evidence]);
  if (signature !== inspectionKey || !panel.firstChild) {
    const sameArea = inspectedArea === selected;
    const expanded = sameArea ? panel.querySelector('.readings')?.open : undefined;
    const evidenceExpanded = sameArea && panel.querySelector('.evidence')?.open;
    inspectedArea = selected;
    inspectionKey = signature;
    const title = el('h3', `${byId[selected].name} · ${reading?.headline || 'Aguardando leitura'}`);
    title.id = 'inspection-title';
    const source = el('p');
    source.id = 'current-source';
    panel.replaceChildren(title, source);
    if (reading?.items.length) {
      const details = el('details', null, 'readings');
      details.open = expanded ?? Boolean(reading.aggregate);
      const severityChart = selected === 'alerts' && reading.aggregate
        && reading.items.every(item => Number.isSafeInteger(item.count) && item.count >= 0);
      const noun = severityChart ? 'Alertas por gravidade' : documentary ? 'Itens do roadmap'
        : reading.aggregate ? 'Leituras agregadas' : 'Leituras da estação';
      details.append(el('summary', `${noun} (${reading.items.length})`));
      const list = el('ul', null, severityChart ? 'severity-chart' : undefined);
      const largestCount = severityChart ? Math.max(1, ...reading.items.map(item => item.count)) : 1;
      for (const [index, item] of reading.items.entries()) {
        const line = el('li');
        const timing = [item.time && stamp.format(item.time),
          item.observedAt && `Coleta às ${clock.format(item.observedAt)}`].filter(Boolean).join(' · ');
        if (severityChart) {
          line.dataset.severity = index;
          const track = el('span', null, 'severity-track');
          track.setAttribute('aria-hidden', 'true');
          const bar = el('span');
          bar.style.width = `${100 * item.count / largestCount}%`;
          track.append(bar);
          line.append(el('span', item.label), track, el('strong', String(item.count)));
          if (timing) line.append(el('small', timing));
        } else {
          const detail = item.count === undefined ? `${statusNames[item.status]} · ${item.detail}` : item.detail;
          line.append(dot(item.status), el('span', item.label), el('small', timing ? `${detail} · ${timing}` : detail));
        }
        list.append(line);
      }
      details.append(list);
      panel.append(details);
    }
    if (reading?.evidence?.length) {
      const details = el('details', null, 'evidence');
      details.open = sameArea ? !!evidenceExpanded : reading.status === 'unknown';
      details.append(el('summary', 'Evidências registradas no roadmap'));
      const list = el('ul');
      for (const entry of reading.evidence) {
        const item = el('li');
        const date = el('time', entry.date.split('-').reverse().join('/'));
        date.dateTime = entry.date;
        item.append(date, el('p', entry.text));
        list.append(item);
      }
      details.append(list);
      panel.append(details);
    }
  }
  const timing = documentary ? 'Arquivo atualizado em' : 'Consultado ou coletado em';
  const time = reading?.observedAt ? `${timing} ${stamp.format(reading.observedAt)}` : 'Sem leitura atual';
  select('current-source').textContent = reading ? `${reading.source} · ${time}` : byId[selected].role;
}

function renderShift() {
  if (!model.now) return;
  select('shift-loading').hidden = true;
  select('shift-groups').hidden = false;
  for (const status of shiftStates) {
    const group = select(`shift-${status}`);
    const matches = stations.filter(({ id }) => model.stations[id]?.status === status);
    const signature = matches.map(({ id }) => id).join(',');
    if (signature !== shiftKeys.get(status)) {
      const focusedId = group.contains(document.activeElement) ? document.activeElement.dataset.station : null;
      shiftKeys.set(status, signature);
      const links = matches.map(({ id, name }) => {
        const button = el('button', name, 'shift-station');
        button.type = 'button';
        button.dataset.station = id;
        button.setAttribute('aria-controls', 'inspection feed');
        button.addEventListener('click', () => {
          pick(id, button, false);
          if (camera.isZoomed()) camera.center(views.get(id).hotspot, false);
        });
        return button;
      });
      group.replaceChildren(...(links.length ? links : [el('span', 'Nenhuma estação', 'shift-empty')]));
      if (focusedId) {
        (links.find(button => button.dataset.station === focusedId) || views.get(focusedId).button).focus({ preventScroll: true });
      }
    }
    for (const button of group.querySelectorAll('button')) {
      button.setAttribute('aria-pressed', String(button.dataset.station === selected));
    }
  }
}

function normalize(value) {
  return value.normalize('NFD').replace(/\p{Diacritic}/gu, '').toLocaleLowerCase('pt-BR');
}

function renderFeed() {
  const state = statusFilter.value;
  const query = normalize(search.value.trim());
  const words = query.split(/\s+/).filter(Boolean);
  const items = (paused?.history ?? model.history).filter(item => {
    if ((selected && item.area !== selected) || (state && item.status !== state)) return false;
    if (!words.length) return true;
    const text = normalize([byId[item.area].name, item.title, item.detail, statusNames[item.status]].join(' '));
    return words.every(word => text.includes(word));
  });
  const filterKey = JSON.stringify([selected, state, query, paused?.streamId ?? model.streamId]);
  const signature = JSON.stringify([filterKey, items.map(item => item.id)]);
  if (signature === feedKey) return;
  const feed = select('feed');
  const scroll = filterKey === lastFilterKey ? feed.scrollTop : 0;
  const focused = feed.contains(document.activeElement) ? document.activeElement.dataset.eventId : undefined;
  lastFilterKey = filterKey;
  feedKey = signature;
  const children = items.map(item => {
    const article = el('article', null, 'feed-item');
    article.dataset.status = item.status;
    const content = el('div');
    const label = el('div', null, 'event-label');
    const date = el('time', stamp.format(item.time), 'event-time');
    date.dateTime = new Date(item.time).toISOString();
    const area = el('button', byId[item.area].name, 'event-area');
    area.type = 'button';
    area.dataset.eventId = String(item.id);
    area.setAttribute('aria-label', `Abrir estação ${byId[item.area].name}`);
    area.addEventListener('click', () => {
      pick(item.area, views.get(item.area).button, false);
      select('previous-station').focus();
    });
    label.append(area, date);
    content.append(label, el('strong', item.title), el('small', item.detail));
    article.append(dot(item.status), content);
    return article;
  });
  const empty = state || query ? 'Nenhum evento corresponde aos filtros.'
    : selected ? 'Nenhuma mudança registrada nesta estação.' : 'Aguardando a primeira leitura.';
  feed.replaceChildren(...(children.length ? children : [el('p', empty, 'empty')]));
  const result = `${items.length} ${items.length === 1 ? 'evento encontrado' : 'eventos encontrados'}`;
  if (select('filter-results').textContent !== result) select('filter-results').textContent = result;
  if (focused) (feed.querySelector(`[data-event-id="${focused}"]`) || search).focus({ preventScroll: true });
  feed.scrollTop = scroll;
}

function renderPause() {
  pauseButton.disabled = !model.now;
  pauseButton.toggleAttribute('data-paused', Boolean(paused));
  const label = paused ? 'Retomar histórico' : 'Pausar histórico';
  pauseButton.setAttribute('aria-label', label);
  pauseButton.title = label;
  pauseButton.children[0].toggleAttribute('hidden', Boolean(paused));
  pauseButton.children[1].toggleAttribute('hidden', !paused);
  const message = select('feed-pause-state');
  message.hidden = !paused;
  if (!paused) return;
  const news = queuedEvents === 1 ? '1 evento novo' : `${queuedEvents} eventos novos`;
  const text = `Histórico pausado · ${news}`;
  if (message.textContent !== text) message.textContent = text;
}

function renderAvatarActivity() {
  motionButton.hidden = reducedMotion.matches;
  motionButton.textContent = motion ? 'Pausar avatares' : 'Animar avatares';
  const recent = [...reactions.values()].sort((a, b) => b.at - a.at
    || Number(b.status === 'warning') - Number(a.status === 'warning') || b.eventId - a.eventId);
  const latest = recent[0];
  const active = latest && performance.now() - latest.at < 9500;
  const state = motion && !reducedMotion.matches ? 'Ronda visual dos avatares' : 'Avatares em repouso';
  const recovery = incident?.kind === 'recovery';
  const summary = recovery ? recoverySummary() : '';
  const key = JSON.stringify([state, latest?.id, active, incident?.id, incident?.changes, summary]);
  if (key === reactionKey) return;
  reactionKey = key;
  const panel = select('avatar-activity');
  const hadFocus = panel.contains(document.activeElement);
  if (!incident && !latest) {
    panel.replaceChildren(el('span', state));
    if (hadFocus) viewport.focus({ preventScroll: true });
    return;
  }
  const station = byId[incident?.source || latest.area];
  const button = el('button');
  button.type = 'button';
  const message = el('span', null, 'avatar-message');
  if (incident) {
    message.append(el('span', recovery ? `Alertas → ${areaName()}` : `${areaName()} → Alertas`));
    const details = incident.changes.map(change => change.text);
    if (incident.source === 'alerts') details.push('Área de origem não informada');
    if (recovery) details.push(summary);
    message.append(el('small', details.join(' · ')));
  } else {
    const action = active && motion && !reducedMotion.matches ? actions[latest.area] : `Última mudança em ${station.name}`;
    message.append(el('span', `${action} · ${latest.headline}`));
    if (latest.title !== latest.headline) message.append(el('small', `${latest.title} · ${latest.detail}`));
  }
  const shownStatus = recovery ? model.stations[incident.source].status : incident ? 'warning' : latest.status;
  button.append(dot(shownStatus), message);
  button.title = incident ? `Abrir ${station.name}` : `${station.name} · ${latest.title} · ${latest.detail}`;
  button.setAttribute('aria-controls', 'inspection feed');
  button.addEventListener('click', () => {
    pick(station.id, views.get(station.id).hotspot, false);
    if (camera.isZoomed()) camera.center(views.get(station.id).hotspot, false);
    select('previous-station').focus({ preventScroll: true });
  });
  panel.replaceChildren(button);
  if (hadFocus) button.focus({ preventScroll: true });
}

function render() {
  renderDaily(model.daily, openReminderStation, model.chatEnabled === true);
  for (const station of stations) {
    const view = views.get(station.id);
    const reading = model.stations[station.id];
    const status = reading?.status || 'unknown';
    view.current.textContent = reading?.headline || station.role;
    view.marker.dataset.status = status;
    view.state.dataset.status = status;
    for (const button of [view.hotspot, view.button]) {
      button.setAttribute('aria-label', `${station.name} · ${statusNames[status]}`);
      button.setAttribute('aria-pressed', String(selected === station.id));
    }
  }
  renderShift();
  inspect();
  renderPause();
  renderFeed();
  renderAvatarActivity();
  updateScene();
}

function connection(label, status) {
  const indicator = select('connection');
  indicator.dataset.status = status;
  indicator.lastElementChild.textContent = label;
}

const stream = new EventSource('/api/events');
stream.onmessage = event => {
  const next = JSON.parse(event.data);
  const sameStream = model.streamId === next.streamId;
  if (sameStream && next.sequence < model.sequence) return;
  const incoming = trackIncidents(next);
  if (paused) queuedEvents += Math.max(0, next.sequence - (sameStream ? model.sequence : 0));
  if (!sameStream) {
    waiting = [];
    nextIncident();
    clearTimeout(reactionTimer);
    reactions.clear();
  }
  if (sameStream && next.sequence > model.sequence) {
    const at = performance.now();
    for (const item of next.history) {
      if (item.id <= model.sequence) continue;
      const prior = reactions.get(item.area);
      if (prior?.at === at && prior.eventId >= item.id) continue;
      const reading = next.stations[item.area];
      const count = reading.items.find(entry => entry.label === item.title)?.count;
      reactions.set(item.area, {
        id: `${next.streamId}:${item.id}`, area: item.area, at, eventId: item.id,
        status: reading.status, headline: reading.headline,
        change: item.area === 'alerts' && count !== undefined
          ? `${item.title} · ${count} ${count === 1 ? 'aberto' : 'abertos'}` : reading.headline,
        title: item.title, detail: item.detail,
      });
    }
    clearTimeout(reactionTimer);
    reactionTimer = setTimeout(() => {
      renderAvatarActivity();
      updateScene();
    }, 9500);
  }
  model = next;
  receiveIncidents(incoming);
  select('mode').textContent = 'Ambiente privado';
  connection('Painel conectado', 'ok');
  select('updated').textContent = `Última sincronização do painel às ${clock.format(next.now)}`;
  clearTimeout(staleTimer);
  staleTimer = setTimeout(() => {
    connection('Painel sem atualização', 'warning');
    model = { ...model, daily: { date: model.daily?.date, status: 'disconnected' }, chatEnabled: false };
    renderDaily(model.daily, openReminderStation, false);
  }, 22_000);
  render();
};
stream.onerror = () => connection('Reconectando', 'warning');
stream.addEventListener('collection-error', () => connection('Coleta interrompida', 'warning'));
select('clear').addEventListener('click', () => pick(null, select('clear')));
motionButton.addEventListener('click', () => {
  motion = !motion;
  renderAvatarActivity();
  updateScene();
});
reducedMotion.addEventListener('change', renderAvatarActivity);
pauseButton.addEventListener('click', () => {
  if (paused) {
    if (queuedEvents) {
      select('feed').scrollTop = 0;
      lastFilterKey = undefined;
    }
    paused = undefined;
  } else {
    paused = { history: model.history, streamId: model.streamId };
  }
  queuedEvents = 0;
  renderPause();
  renderFeed();
});
select('previous-station').addEventListener('click', () => stepStation(-1));
select('next-station').addEventListener('click', () => stepStation(1));
select('locate-station').addEventListener('click', () => {
  camera.center(views.get(selected).hotspot);
  viewport.focus({ preventScroll: true });
  viewport.scrollIntoView({ block: 'nearest' });
});
search.addEventListener('input', renderFeed);
statusFilter.addEventListener('change', renderFeed);
document.addEventListener('keydown', event => {
  if (event.key !== 'Escape' || select('escritorio').hidden) return;
  if (event.target === search && search.value) {
    search.value = '';
    renderFeed();
    event.preventDefault();
  } else if (selected) pick(null, select('clear'));
  else if (camera.isZoomed()) camera.reset();
});

function showClock() {
  select('clock').textContent = clock.format(Date.now());
}
showClock();
setInterval(showClock, 1000);
showView();
render();

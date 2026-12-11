import { stations } from './scene.js';

const dateFormat = new Intl.DateTimeFormat('pt-BR', { dateStyle: 'long', timeZone: 'UTC' });
const stationNames = new Map(stations.map(({ id, name }) => [id, name]));
const messages = {
  waiting: 'Aguardando a leitura do roadmap.',
  unavailable: 'A leitura do roadmap está indisponível.',
  empty: 'Nenhuma ação pendente indicada para hoje.',
  awaiting_review: 'A conclusão técnica aguarda a revisão dos critérios abertos no roadmap.',
  disconnected: 'Aguardando reconexão para consultar a prioridade atual.',
  complete: 'Todos os marcos da trilha do projeto têm conclusão registrada.',
};
let lastPlan;
let openArea;
let chatDay;
const dispatches = new Map();
const chatLink = /^codex:\/\/threads\/[\da-f]{8}(?:-[\da-f]{4}){3}-[\da-f]{12}$/i;

async function dispatchTask(dispatch, date, taskId) {
  if (!['idle', 'error', 'pending'].includes(dispatch.status)) return;
  dispatch.status = 'sending';
  dispatch.paint();
  try {
    const response = await fetch('/api/daily/start', {
      method: 'POST', mode: 'same-origin', redirect: 'error', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ date, taskId }), signal: AbortSignal.timeout(30_000),
    });
    if (!response.ok) throw new Error('dispatch');
    const result = await response.json();
    if (!['queued', 'queued_open_chat', 'already_started', 'pending', 'check_chat'].includes(result.status)) throw new Error('response');
    dispatch.status = result.status;
    dispatch.url = typeof result.chatUrl === 'string' && chatLink.test(result.chatUrl) ? result.chatUrl : '';
  } catch {
    dispatch.status = 'error';
    dispatch.url = '';
  }
  dispatch.paint();
}

function chatAction(task, date, enabled) {
  const group = document.createElement('div');
  group.className = 'daily-chat';
  const message = document.createElement('span');
  message.className = 'daily-chat-status';
  message.setAttribute('role', 'status');
  message.setAttribute('aria-live', 'polite');
  message.tabIndex = -1;
  if (!enabled) {
    message.textContent = 'Chat local indisponível.';
    group.append(message);
    return group;
  }
  const button = document.createElement('button');
  button.type = 'button';
  button.dataset.startTask = task.id;
  const link = document.createElement('a');
  link.className = 'daily-chat-link';
  link.textContent = 'Abrir este chat';
  group.append(button, message, link);

  const dispatch = dispatches.get(task.id) ?? { status: 'idle', url: '' };
  dispatches.set(task.id, dispatch);
  const notices = {
    idle: '', sending: 'Enviando a tarefa…',
    queued: 'A tarefa entrou na fila deste chat.',
    queued_open_chat: 'A tarefa está na fila. Abra este chat para retomar.',
    already_started: 'A tarefa já está na fila deste chat.',
    pending: 'Envio em processamento. A inclusão na fila ainda aguarda confirmação.',
    check_chat: 'O envio ficou sem confirmação. Abra este chat para conferir a fila.',
    error: 'Não foi possível confirmar o envio. Você pode tentar novamente.',
  };
  dispatch.paint = () => {
    const { status, url } = dispatch;
    const complete = ['queued', 'queued_open_chat', 'already_started', 'check_chat'].includes(status);
    const wasFocused = document.activeElement === button;
    group.dataset.state = status;
    button.hidden = complete;
    button.setAttribute('aria-disabled', String(status === 'sending'));
    if (status === 'pending') button.textContent = 'Consultar envio';
    else if (status === 'error') button.textContent = 'Tentar novamente';
    else button.textContent = 'Iniciar tarefa neste chat';
    message.textContent = notices[status];
    link.hidden = !url;
    if (url) link.href = url;
    else link.removeAttribute('href');
    if (complete && wasFocused) (url ? link : message).focus({ preventScroll: true });
  };
  button.addEventListener('click', () => dispatchTask(dispatch, date, task.id));
  dispatch.paint();
  return group;
}

function taskRow(task, expanded, date, chatEnabled) {
  const row = document.createElement('li');
  row.dataset.taskId = task.id;
  const details = document.createElement('details');
  details.open = expanded;
  const summary = document.createElement('summary');
  summary.textContent = task.title;
  if (task.milestone) {
    const milestone = document.createElement('small');
    milestone.textContent = task.milestone;
    summary.append(milestone);
  }
  const evidence = document.createElement('p');
  const label = document.createElement('strong');
  label.textContent = 'Evidência esperada';
  evidence.append(label, ` · ${task.evidence}`);
  details.append(summary);
  if (task.nextStep) {
    const step = document.createElement('p');
    const label = document.createElement('strong');
    label.textContent = 'Passo de hoje';
    step.append(label, ` · ${task.nextStep}`);
    details.append(step);
  }
  details.append(evidence);
  row.append(details);

  const station = stationNames.get(task.area);
  if (station) {
    const button = document.createElement('button');
    button.type = 'button';
    button.dataset.area = task.area;
    button.textContent = station;
    button.title = `Abrir estação ${station}`;
    button.setAttribute('aria-label', button.title);
    button.setAttribute('aria-controls', 'inspection');
    button.addEventListener('click', () => openArea(task.area));
    row.append(button);
  }
  row.append(chatAction(task, date, chatEnabled));
  return row;
}

export function renderDaily(plan, onOpenArea, chatEnabled = false) {
  openArea = onOpenArea;
  const signature = JSON.stringify([plan ?? null, chatEnabled]);
  if (signature === lastPlan) return;
  lastPlan = signature;
  const day = plan?.date;
  if (day !== chatDay) {
    dispatches.clear();
    chatDay = day;
  }
  const status = plan?.status ?? 'waiting';
  const tasks = status === 'ready' ? plan.tasks : [];
  const state = document.getElementById('daily-state');
  state.classList.toggle('sr-only', tasks.length > 0);
  state.textContent = messages[status] ?? messages.empty;
  if (tasks.length) {
    state.textContent = tasks.length === 1 ? '1 ação indicada para hoje.' : `${tasks.length} ações indicadas para hoje.`;
  } else if (status === 'awaiting_review' && plan.nextCriterion) {
    const { title, area } = plan.nextCriterion;
    const station = stationNames.get(area);
    state.textContent = ['Próxima prioridade no roadmap', station, title].filter(Boolean).join(' · ');
  }

  const time = document.getElementById('daily-date');
  const date = new Date(`${plan?.date}T12:00:00Z`);
  time.hidden = !Number.isFinite(date.getTime());
  if (!time.hidden) {
    time.dateTime = plan.date;
    time.textContent = dateFormat.format(date);
  }
  const source = document.getElementById('daily-source');
  source.hidden = !plan?.source;
  source.textContent = plan?.source ? `Fonte · ${plan.source}` : '';
  if (plan?.sourceUrl) {
    const link = document.createElement('a');
    link.href = plan.sourceUrl;
    link.target = '_blank';
    link.rel = 'noopener noreferrer';
    link.textContent = 'Conferir no roadmap';
    source.append(' · ', link);
  }

  const completion = document.getElementById('daily-completion');
  completion.hidden = !plan || status === 'unavailable' || !Number.isInteger(plan.total) || plan.total <= 0
    || !Number.isInteger(plan.done) || plan.done < 0 || plan.done > plan.total;
  if (!completion.hidden) {
    const { done, total } = plan;
    const count = document.getElementById('daily-count');
    count.textContent = `${done} de ${total} ${total === 1 ? 'marco da trilha concluído' : 'marcos da trilha concluídos'}`;
    const progress = document.getElementById('daily-progress');
    progress.max = total;
    progress.value = done;
  }

  const milestones = document.getElementById('daily-milestones');
  const milestoneList = document.getElementById('daily-milestone-list');
  const states = { complete: 'Concluído', current: 'Em foco', accepted: 'Rodada aceita', pending: 'Pendente' };
  const items = (plan?.milestones ?? []).map(({ name, state }) => {
    const item = document.createElement('li');
    item.dataset.state = state;
    const title = document.createElement('span');
    title.textContent = name;
    const label = document.createElement('small');
    label.textContent = states[state];
    item.append(title, label);
    return item;
  });
  milestoneList.replaceChildren(...items);
  milestones.hidden = !items.length;

  const list = document.getElementById('daily-tasks');
  const focused = document.activeElement;
  const focusedId = list.contains(focused) ? focused.closest('li')?.dataset.taskId : null;
  const collapsed = new Set(Array.from(list.querySelectorAll('details:not([open])'), item => item.parentElement.dataset.taskId));
  const rows = tasks.map(task => taskRow(task, !collapsed.has(task.id), plan.date, chatEnabled));
  list.replaceChildren(...rows);
  list.hidden = !rows.length;
  if (focusedId) {
    const control = focused.matches('[data-start-task]') ? '[data-start-task]:not([hidden])'
      : focused.matches('[data-area]') ? '[data-area]' : focused.matches('.daily-chat-status') ? '.daily-chat-status' : focused.tagName;
    const next = rows.find(row => row.dataset.taskId === focusedId)?.querySelector(control);
    (next ?? document.getElementById('daily-title')).focus({ preventScroll: true });
  }
}

import { readFile, readdir } from 'node:fs/promises';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

const dayMs = 86_400_000;
const rotationStart = '2026-11-24';
const profileUrl = 'https://api.github.com/repos/raphaelguterres/raphaelguterres/contents/roadmaps/PROGRESSO.md?ref=main';
const profileRefreshMs = 90_000;
const profilePage = 'https://github.com/raphaelguterres/raphaelguterres/blob/main/roadmaps/PROGRESSO.md';
const evidenceDirectory = fileURLToPath(new URL('../docs/', import.meta.url));
// Evidence accepted by the owner, even though the main profile checklist predates that acceptance.
// https://github.com/raphaelguterres/threat-hunting-detection-lab/blob/59eeef6/docs/m1-final-review-20261110.md
const acceptedM1 = 'M1 · aceite do proprietário em 10/11/2026 (59eeef6)';
const dates = new Intl.DateTimeFormat('en-CA', {
  timeZone: 'America/Sao_Paulo', year: 'numeric', month: '2-digit', day: '2-digit',
});
const prettyDate = iso => iso.split('-').reverse().join('/');
const normalize = text => text.normalize('NFD').replace(/\p{M}/gu, '').replace(/[*_`]/g, '').toLowerCase();
const milestoneNames = ['M0 · Engenharia de detecção', 'M1 · Threat Hunting', 'M2 · AppSec e DevSecOps',
  'M3 · Resposta a incidentes e SOAR', 'M4 · Segurança em nuvem e IaC'];
const reopened = text => /\bm1\b.{0,45}(reaberto|reabertura)|aceite.{0,25}(revogado|retirado)/.test(normalize(text));

// Match a check by its wording, so adding or reordering a row cannot transfer its credit.
// Each alternative is an independent, small piece of the same outstanding deliverable.
const groups = [
  { area: 'alerts', checks: [
    ['criar e testar cinco', 'Revisar a evidência de uma regra já testada', 'Registrar o objetivo, o resultado observado e a referência de um teste.'],
    ['correlacionar seis eventos', 'Conferir a correspondência de um evento documentado', 'Registrar as fontes consultadas e o resultado da conferência com dados sanitizados.'],
    ['preparar verificador', 'Revisar um teste do verificador offline', 'Anotar a entrada de exemplo, o resultado esperado e o observado.'],
    ['inspecionar independentemente', 'Conferir uma evidência já coletada no Discover', 'Registrar somente o resultado agregado e a referência sanitizada.'],
    ['conferir os mesmos seis', 'Revisar a correspondência entre as três fontes', 'Atualizar uma linha da matriz de conferência e apontar eventuais lacunas.'],
    ['documentar aceite', 'Preparar o registro de aceite de uma regra', 'Vincular uma evidência sanitizada ao critério de aceite correspondente.'],
    ['revisar o [estudo', 'Revisar a limitação de um estudo de caso', 'Registrar o escopo observado e uma limitação apoiada por evidência.'],
  ] },
  { area: 'alerts', checks: [
    ['planejar tres hipoteses', 'Delimitar uma hipótese de investigação', 'Registrar a pergunta, a fonte autorizada e uma explicação alternativa.'],
    ['implementar correlacionador', 'Revisar um controle negativo do correlacionador', 'Registrar o resultado de um teste offline existente com dados fictícios.'],
    ['construir tres timelines', 'Organizar uma linha do tempo de evidências existentes', 'Relacionar dois registros sanitizados e documentar a incerteza.'],
    ['demonstrar tuning', 'Revisar um falso positivo documentado', 'Relacionar um resultado observado à justificativa de manter ou ajustar a regra.'],
    ['atualizar cobertura', 'Revisar uma entrada da matriz de cobertura', 'Associar uma técnica à evidência observada e registrar a limitação.'],
    ['publicar estudos', 'Preparar um estudo de caso para revisão', 'Reunir objetivo, resultado sanitizado, limitações e referência ao aceite.'],
  ] },
  { area: 'apps', checks: [
    ['modelagem de ameacas', 'Mapear uma entrada da aplicação própria', 'Registrar origem, destino, dado tratado e controle existente em um fluxo autorizado.',
      'Identificar uma fronteira de confiança da aplicação', 'Documentar em um fluxo quem pode enviar dados, qual permissão é necessária e onde ela é verificada.',
      'Revisar um risco do modelo de ameaças', 'Escolher um ativo em escopo e registrar o risco, um controle defensivo e a evidência disponível.'],
    ['sast, secret scanning', 'Inventariar um controle de segurança do CI', 'Anotar a etapa, o resultado esperado e uma execução sanitizada existente.',
      'Conferir a rastreabilidade de um componente no SBOM', 'Registrar uma dependência declarada, a versão e onde aparece no inventário.'],
    ['dast com escopo', 'Documentar os limites da validação de aplicação', 'Registrar ambiente próprio autorizado, limite de requisições e condição de parada para revisão.'],
    ['dois ciclos evidenciados', 'Documentar um ciclo de correção já observado', 'Vincular um achado sanitizado, a correção correspondente e o resultado do teste de regressão.',
      'Conferir a evidência de regressão de uma correção', 'Anotar qual comportamento o teste protege e referenciar o resultado observado.'],
    ['runbook de escopo', 'Escrever uma etapa do procedimento de triagem', 'Registrar entrada, decisão esperada e evidência que permite revisar a decisão.'],
  ] },
  { area: 'alerts', checks: [
    ['criar repositorio', 'Definir o escopo do laboratório de resposta', 'Preparar uma seção do README com objetivo, responsáveis e limites do laboratório.'],
    ['modelo de caso', 'Definir um campo do registro de incidente', 'Documentar um exemplo fictício, sua origem e a regra de preenchimento.'],
    ['triagem deterministica', 'Revisar uma regra de classificação de alertas', 'Registrar uma entrada fictícia, a classificação esperada e a justificativa.'],
    ['playbooks em dry-run', 'Descrever uma decisão de resposta simulada', 'Registrar o ponto de aprovação humana, o resultado simulado e o critério de interrupção.'],
    ['testar falhas', 'Revisar um cenário de falha em modo simulado', 'Documentar um caso de duplicação ou timeout e o resultado esperado na auditoria.'],
    ['relatorio final', 'Consolidar uma métrica do laboratório', 'Vincular um valor observado à fonte, ao período e à limitação da medida.'],
  ] },
  { area: 'infra', checks: [
    ['escolher aws', 'Delimitar o escopo do laboratório de nuvem', 'Registrar a nuvem escolhida, o limite de custo e os recursos permitidos no plano.'],
    ['criar repositorio', 'Preparar a documentação inicial do laboratório de nuvem', 'Registrar o objetivo e os limites de custo e acesso no README do projeto.'],
    ['infraestrutura minima', 'Revisar um componente do desenho de infraestrutura', 'Descrever o recurso, a dependência e o procedimento de remoção previsto.'],
    ['iam de privilegio', 'Revisar uma permissão do laboratório', 'Relacionar uma função à permissão mínima e ao resultado negativo esperado.'],
    ['coletar logs', 'Documentar o sinal esperado de uma detecção na nuvem', 'Registrar a fonte de auditoria, um exemplo fictício e o critério de validação.'],
    ['documentar custos', 'Revisar um item do encerramento do laboratório', 'Registrar um recurso previsto, seu custo e a evidência necessária para confirmar a remoção.'],
  ] },
];

function parseProfile(markdown) {
  const sections = Array(groups.length);
  let current;
  let reopenedM1 = false;
  let acceptedM2Round = false;
  for (const line of markdown.split(/\r?\n/)) {
    if (/^#{1,3}\s/.test(line)) {
      const match = /^###\s+M([0-4])\b/i.exec(line);
      current = match ? Number(match[1]) : undefined;
      if (current !== undefined) {
        if (sections[current]) throw new Error('duplicate');
        sections[current] = [];
      }
      if (current === 1 && reopened(line)) reopenedM1 = true;
      continue;
    }
    if (current === 1 && reopened(line)) reopenedM1 = true;
    if (current === 2 && line.trim() === '<!-- office:accepted-round M2 -->') acceptedM2Round = true;
    const check = /^\s*[-*]\s+\[([ xX])\]\s+(.+?)\s*$/.exec(line);
    if (current === undefined || !check) continue;
    const key = normalize(check[2]);
    const spec = groups[current].checks.find(([prefix]) => key.startsWith(prefix));
    const title = check[2].replace(/\[([^\]]+)\]\([^)]+\)/g, '$1').replace(/\*\*|__|`/g, '');
    sections[current].push({ checked: check[1].toLowerCase() === 'x', title, spec });
  }
  if (Array.from(sections).some(section => !section)) throw new Error('incomplete');
  if (sections.every(section => !section.length)) return { sections, reopenedM1 };
  for (const [index, rows] of sections.entries()) {
    // A truncated or incompatible document must not silently shorten the full track.
    const known = rows.map(row => row.spec).filter(Boolean);
    if (rows.length < groups[index].checks.length || new Set(known).size !== known.length) throw new Error('incomplete');
  }
  return { sections, reopenedM1, acceptedM2Round };
}

let currentRead;
let lastRead;
let retryAfter = 0;
async function publicProfile() {
  const now = Date.now();
  if (now < retryAfter) return lastRead;
  if (currentRead) return currentRead;
  currentRead = (async () => {
    try {
      const response = await fetch(profileUrl, {
        headers: { Accept: 'application/vnd.github.raw+json' },
        signal: AbortSignal.timeout(2200),
        redirect: 'error',
        cache: 'no-cache',
      });
      if (!response.ok) throw new Error('offline');
      const body = await response.text();
      if (body.length > 180_000) throw new Error('invalid');
      lastRead = { markdown: body, verified: dates.format(now) };
    } catch {
      lastRead = undefined;
    }
    retryAfter = now + profileRefreshMs;
    return lastRead;
  })();
  try { return await currentRead; } finally { currentRead = undefined; }
}

function ageInDays(date, verified) {
  return (Date.parse(date) - Date.parse(verified)) / dayMs;
}

async function getProfile() {
  const file = process.env.OFFICE_PLENO_PROGRESS_PATH;
  if (file) {
    const markdown = await readFile(file, 'utf8');
    const updated = /[UÚ]ltima atualiza[çc][ãa]o:\*{0,2}\s*(\d{2}\/\d{2}\/\d{4})/i.exec(markdown);
    const source = 'PROGRESSO.md local' + (updated ? ' · diário de ' + updated[1] : '');
    return { ...parseProfile(markdown), source };
  }
  const read = await publicProfile();
  if (read) {
    return { ...parseProfile(read.markdown), source: 'Perfil GitHub · verificado em ' + prettyDate(read.verified),
      sourceUrl: profilePage };
  }
  return { source: 'Perfil GitHub indisponível · aguardando leitura do roadmap' };
}

async function reconcileM1(rows, reopenedM1) {
  const file = process.env.OFFICE_PLENO_LAB_PATH;
  let source = acceptedM1;
  if (file) {
    const text = normalize(await readFile(file, 'utf8'));
    if (reopened(text)) reopenedM1 = true;
    const accepted = text.split(/\r?\n\s*\r?\n/).some(paragraph =>
      /\bm1\b/.test(paragraph) && /\b17\s*\/\s*17\b/.test(paragraph) && /proprietario aprovou/.test(paragraph));
    if (!reopenedM1 && !accepted) throw new Error('lab');
    source = 'M1 · aceite 17/17 do proprietário no documento local';
  }
  if (reopenedM1) {
    if (rows.every(row => row.checked)) throw new Error('conflicting');
    return 'M1 · reabertura registrada';
  }
  for (const row of rows) if (row.spec) row.checked = true;
  return source;
}

async function acceptedSteps() {
  const directory = process.env.OFFICE_PLENO_EVIDENCE_DIR || evidenceDirectory;
  const files = await readdir(directory, { withFileTypes: true });
  const evidence = await Promise.all(files
    .filter(file => file.isFile() && /^M[0-4]-[\w-]+\.md$/i.test(file.name))
    .map(file => readFile(join(directory, file.name), 'utf8')));
  const accepted = new Set();
  for (const markdown of evidence) {
    let inAcceptance = false;
    for (const line of markdown.split(/\r?\n/)) {
      if (/^#{1,2}\s/.test(line)) inAcceptance = /^## Aceite\s*$/.test(line);
      const match = inAcceptance && /^- \[[xX]\]\s+<!-- office-step: (M[0-4]-\d+-\d+) -->\s+\S/.exec(line);
      if (match) accepted.add(match[1]);
    }
  }
  return accepted;
}

function dailyTask(group, row, index, date, accepted) {
  const milestone = 'M' + group;
  const task = { title: row.title, area: groups[group].area, milestone: milestoneNames[group] };
  if (!row.spec) return {
    ...task, id: milestone + '-revisao-' + (index + 1),
    evidence: 'Registrar o escopo, o primeiro passo defensivo e a evidência de aceite para esse item.',
  };
  const spec = row.spec;
  const count = (spec.length - 1) / 2;
  const offset = ageInDays(date, rotationStart);
  const number = groups[group].checks.indexOf(spec) + 1;
  const first = ((offset % count) + count) % count;
  for (let i = 0; i < count; i++) {
    const slice = (first + i) % count;
    const id = milestone + '-' + number + '-' + (slice + 1);
    if (!accepted.has(id)) {
      return { ...task, id, nextStep: spec[1 + slice * 2], evidence: spec[2 + slice * 2] };
    }
  }
  return null;
}

export async function buildDailyPlan({ now = Date.now() } = {}) {
  const date = dates.format(typeof now === 'string' ? new Date(now) : now);
  const plan = { date, status: 'unavailable', tasks: [], done: 0, total: groups.length, source: '' };
  try {
    const { sections, source, sourceUrl, reopenedM1, acceptedM2Round } = await getProfile();
    plan.source = source;
    if (sourceUrl) plan.sourceUrl = sourceUrl;
    if (!sections) return plan;
    if (sections.every(rows => !rows.length)) return { ...plan, status: 'empty' };
    plan.source += ' · ' + await reconcileM1(sections[1], reopenedM1);
    const completed = sections.map(rows => rows.every(row => row.checked));
    const group = completed.findIndex((done, index) => !done && !(index === 2 && acceptedM2Round));
    plan.done = completed.filter(Boolean).length;
    plan.milestones = completed.map((done, index) => ({
      name: milestoneNames[index],
      state: done ? 'complete' : index === group ? 'current' : index === 2 && acceptedM2Round ? 'accepted' : 'pending',
    }));
    if (group < 0) return { ...plan, status: plan.done === plan.total ? 'complete' : 'awaiting_review' };
    const accepted = await acceptedSteps();
    for (const [index, row] of sections[group].entries()) {
      if (row.checked) continue;
      const task = dailyTask(group, row, index, date, accepted);
      if (task) return { ...plan, status: 'ready', tasks: [task] };
    }
    const { title } = sections[group].find(row => !row.checked);
    const nextCriterion = { title, area: groups[group].area };
    return { ...plan, status: 'awaiting_review', nextCriterion };
  } catch {
    return { ...plan, status: 'unavailable', source: 'Fontes da trilha indisponíveis ou inconsistentes' };
  }
}

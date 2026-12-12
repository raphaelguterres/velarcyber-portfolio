import assert from 'node:assert/strict';
import { mkdtemp, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import test from 'node:test';
import { buildDailyPlan } from '../daily-plan.mjs';

const tuesday = '2026-11-24T12:00:00-03:00';
const headings = [
  ['Criar e testar cinco regras', 'Correlacionar seis eventos', 'Preparar verificador', 'Inspecionar independentemente',
    'Conferir os mesmos seis', 'Documentar aceite', 'Revisar o [estudo de caso](relato.md)'],
  ['Planejar três hipóteses', 'Implementar correlacionador', 'Construir três timelines', 'Demonstrar tuning',
    'Atualizar cobertura', 'Publicar estudos'],
  ['Modelagem de ameaças', 'SAST, secret scanning', 'DAST com escopo', 'Dois ciclos evidenciados', 'Runbook de escopo'],
  ['Criar repositório', 'Modelo de caso', 'Triagem determinística', 'Playbooks em dry-run', 'Testar falhas', 'Relatório final'],
  ['Escolher AWS', 'Criar repositório', 'Infraestrutura mínima', 'IAM de privilégio', 'Coletar logs', 'Documentar custos'],
];
const accepted = 'M1 concluído em 17/17. O proprietário aprovou as evidências e o encerramento do M1.';

function checklist(isDone = group => group === 0) {
  return headings.map((checks, group) => [
    '### M' + group + ' — Marco', ...checks.map((line, index) => '- [' + (isDone(group, index) ? 'x' : ' ') + '] ' + line),
  ].join('\n')).join('\n\n') + '\n### Etapa avançada\n- [ ] B1\n';
}

async function files(t) {
  const directory = await mkdtemp(join(tmpdir(), 'office-plan-'));
  t.after(() => rm(directory, { recursive: true, force: true }));
  const progress = join(directory, 'PROGRESSO.md');
  const lab = join(directory, 'README.md');
  for (const [key, value] of [['OFFICE_PLENO_PROGRESS_PATH', progress], ['OFFICE_PLENO_LAB_PATH', lab],
    ['OFFICE_PLENO_EVIDENCE_DIR', directory]]) {
    const original = process.env[key];
    process.env[key] = value;
    t.after(() => {
      if (original === undefined) delete process.env[key];
      else process.env[key] = original;
    });
  }
  await Promise.all([writeFile(progress, checklist()), writeFile(lab, accepted)]);
  return { progress, lab, directory };
}

test('aceite local faz a prioridade avançar sem concluir a caixa oficial', async t => {
  const { directory } = await files(t);
  const path = join(directory, 'M2-EVIDENCIA.md');
  const line = (id, mark = 'x') => `- [${mark}] <!-- office-step: ${id} --> Evidência do proprietário`;
  const plan = now => buildDailyPlan({ now: now || tuesday });
  await writeFile(path, `## Testes\n${line('M2-1-1')}\n## Aceite\n${line('M2-1-1', ' ')}\n`);
  assert.equal((await plan()).tasks[0].id, 'M2-1-1');
  await writeFile(path, `## Aceite\n${line('M2-1-1')}\n`);
  const after = await plan();
  assert.equal(after.tasks[0].id, 'M2-1-2');
  assert.equal(after.done, 2);
  assert.equal(after.milestones[2].state, 'current');
  assert.equal((await plan('2026-11-27T12:00:00-03:00')).tasks[0].id, 'M2-1-2');
  await writeFile(path, `## Aceite\n${[1, 2, 3].map(step => line(`M2-1-${step}`)).join('\n')}\n`);
  assert.match((await plan()).tasks[0].id, /^M2-2-/);
});

test('uma ação estável de M2, virada à meia-noite em São Paulo e progresso somente por evidência', async t => {
  const { progress } = await files(t);
  const plan = await buildDailyPlan({ now: tuesday });
  assert.equal(plan.status, 'ready');
  assert.deepEqual([plan.date, plan.done, plan.total], ['2026-11-24', 2, 5]);
  assert.equal(plan.tasks.length, 1);
  assert.equal(plan.tasks[0].milestone, 'M2 · AppSec e DevSecOps');
  assert.equal(plan.tasks[0].area, 'apps');
  assert.equal(plan.tasks[0].title, headings[2][0]);
  assert.deepEqual(plan.milestones.map(item => item.state), ['complete', 'complete', 'current', 'pending', 'pending']);
  assert.equal(plan.tasks[0].nextStep, 'Mapear uma entrada da aplicação própria');
  assert.match(plan.tasks[0].evidence, /origem, destino/);
  assert.deepEqual(await buildDailyPlan({ now: '2026-11-25T02:59:59Z' }), plan);
  const tomorrow = await buildDailyPlan({ now: '2026-11-25T03:00:00Z' });
  assert.notEqual(tomorrow.tasks[0].id, plan.tasks[0].id);
  assert.equal(tomorrow.done, 2);
  assert.match(tomorrow.tasks[0].id, /^M2-1-/);
  await writeFile(progress, checklist((group, index) => group === 0 || (group === 2 && index === 0)));
  assert.match((await buildDailyPlan({ now: tuesday })).tasks[0].id, /^M2-2-/);
  await writeFile(progress, checklist(group => group <= 2));
  assert.match((await buildDailyPlan({ now: tuesday })).tasks[0].id, /^M3-/);
  await writeFile(progress, checklist(group => group <= 3));
  assert.match((await buildDailyPlan({ now: tuesday })).tasks[0].id, /^M4-/);
  await writeFile(progress, checklist(group => group === 0 || group === 4));
  const outOfOrder = await buildDailyPlan({ now: tuesday });
  assert.equal(outOfOrder.done, 3);
  assert.equal(outOfOrder.milestones[2].state, 'current');
  assert.equal(outOfOrder.milestones[4].state, 'complete');
  await writeFile(progress, checklist(() => true));
  const complete = await buildDailyPlan({ now: tuesday });
  assert.deepEqual([complete.status, complete.done, complete.tasks.length], ['complete', 5, 0]);
});

test('o aceite dos passos do M4 expõe o próximo critério técnico aberto', async t => {
  const { progress, directory } = await files(t);
  const markdown = checklist((group, index) => group !== 2 && (group < 4 || index === 0))
    .replace('### M3', '<!-- office:accepted-round M2 -->\n\n### M3');
  const steps = [2, 3, 4, 5, 6].map(index => `- [x] <!-- office-step: M4-${index}-1 --> Aceite registrado`);
  await Promise.all([
    writeFile(progress, markdown),
    writeFile(join(directory, 'M4-EVIDENCIA.md'), ['## Aceite', ...steps].join('\n')),
  ]);
  const plan = await buildDailyPlan({ now: tuesday });
  assert.equal(plan.status, 'awaiting_review');
  assert.deepEqual(plan.nextCriterion, { title: 'Criar repositório', area: 'infra' });
  assert.deepEqual(plan.tasks, []);
  assert.equal(plan.done, 3);
  assert.equal(plan.milestones[4].state, 'current');
});

test('ausência, duplicação, truncamento e reabertura contraditória nunca encerram a trilha', async t => {
  const { progress, lab } = await files(t);
  for (const document of ['', '### M0\n- [x] Criar e testar cinco', checklist() + '\n### M2\n',
    checklist(() => true).replace('- [x] Documentar custos', ''), checklist().replace('### M1', '### outro')]) {
    await writeFile(progress, document);
    assert.equal((await buildDailyPlan({ now: tuesday })).status, 'unavailable');
  }
  await writeFile(progress, headings.map((_, i) => '### M' + i).join('\n'));
  assert.equal((await buildDailyPlan({ now: tuesday })).status, 'empty');
  await writeFile(progress, checklist(() => true));
  await writeFile(lab, accepted + '\n\nM1 reaberto para revisão.');
  assert.equal((await buildDailyPlan({ now: tuesday })).status, 'unavailable');
  await writeFile(lab, accepted);
  await writeFile(progress, checklist(() => true).replace('### M1 — Marco', '### M1 — reaberto'));
  assert.equal((await buildDailyPlan({ now: tuesday })).status, 'unavailable');
  await writeFile(progress, checklist().replace('### M1 — Marco', '### M1 — reaberto'));
  assert.match((await buildDailyPlan({ now: tuesday })).tasks[0].id, /^M1-/);
  await rm(lab);
  assert.equal((await buildDailyPlan({ now: tuesday })).status, 'unavailable');
});

test('rodada M2 aceita no roadmap libera a prioridade M3 e preserva o checklist técnico', async t => {
  const { progress } = await files(t);
  const marker = '<!-- office:accepted-round M2 -->';
  const record = (markdown) => markdown.replace('### M3', marker + '\n\n### M3');
  await writeFile(progress, record(checklist()));
  const active = await buildDailyPlan({ now: tuesday });
  assert.equal(active.done, 2);
  assert.equal(active.milestones[2].state, 'accepted');
  assert.equal(active.milestones[3].state, 'current');
  assert.match(active.tasks[0].id, /^M3-/);
  await writeFile(progress, record(checklist(group => group !== 2)));
  assert.equal((await buildDailyPlan({ now: tuesday })).status, 'awaiting_review');
});

test('somente uma caixa realmente aberta pode fornecer a tarefa, inclusive para critérios novos', async t => {
  const { progress } = await files(t);
  await writeFile(progress, checklist().replace('### M2', '- [ ] Revisar uma entrega nova de M1\n\n### M2'));
  const pending = await buildDailyPlan({ now: tuesday });
  assert.equal(pending.done, 1);
  assert.match(pending.tasks[0].id, /^M1-revisao/);
  assert.equal(pending.tasks[0].title, 'Revisar uma entrega nova de M1');
  await writeFile(progress, checklist().replace('Modelagem de ameaças', 'Novo nome oficial para o critério'));
  const renamed = await buildDailyPlan({ now: tuesday });
  assert.equal(renamed.done, 2);
  assert.match(renamed.tasks[0].id, /^M2-revisao/);
  assert.equal(renamed.tasks[0].title, 'Novo nome oficial para o critério');
  await rm(progress);
  const missing = await buildDailyPlan({ now: tuesday, demo: true });
  assert.equal(missing.status, 'unavailable');
  assert.deepEqual(missing.tasks, []);
});

test('falha remota não inventa pendência e compartilha a espera entre leituras', async t => {
  await files(t);
  delete process.env.OFFICE_PLENO_PROGRESS_PATH;
  delete process.env.OFFICE_PLENO_LAB_PATH;
  let calls = 0;
  t.mock.method(globalThis, 'fetch', async () => { calls++; throw new Error('offline'); });
  const { buildDailyPlan: fresh } = await import('../daily-plan.mjs?offline');
  const [a, b] = await Promise.all([fresh({ now: tuesday }), fresh({ now: tuesday })]);
  assert.deepEqual(a, b);
  assert.match(a.source, /indisponível/);
  assert.equal(a.status, 'unavailable');
  assert.deepEqual(a.tasks, []);
  await fresh({ now: tuesday });
  assert.equal(calls, 1);
});

test('consulta pública compartilha a leitura, incorpora as caixas marcadas e ignora a etapa sênior', async t => {
  await files(t);
  delete process.env.OFFICE_PLENO_PROGRESS_PATH;
  let calls = 0;
  t.mock.method(globalThis, 'fetch', async (url, options) => {
    calls++;
    assert.match(url, /api\.github\.com\/repos\/raphaelguterres\/raphaelguterres\/contents\/roadmaps\/PROGRESSO\.md\?ref=main$/);
    assert.equal(options.headers.Accept, 'application/vnd.github.raw+json');
    assert.ok(options.signal instanceof AbortSignal);
    return new Response(checklist(() => true));
  });
  const { buildDailyPlan: fresh } = await import('../daily-plan.mjs?online');
  const plan = await fresh({ now: tuesday });
  assert.equal(plan.status, 'complete');
  assert.equal(plan.total, 5);
  assert.match(plan.source, /Perfil GitHub/);
  assert.deepEqual(await fresh({ now: tuesday }), plan);
  assert.equal(calls, 1);
});

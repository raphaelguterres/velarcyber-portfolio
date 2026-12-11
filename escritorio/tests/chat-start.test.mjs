import test from 'node:test';
import assert from 'node:assert/strict';
import { mkdtemp, readFile, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { randomUUID } from 'node:crypto';
import { createChatBridge } from '../chat-start.mjs';

const task = { id: 'M2-1-1', title: 'Mapear uma entrada', milestone: 'M2', evidence: 'Registrar origem e destino.' };
const plan = { date: '2026-11-24' };

async function fixture(t, script) {
  const dir = await mkdtemp(join(tmpdir(), 'office-queue-test-'));
  t.after(() => rm(dir, { recursive: true, force: true }));
  const cli = join(dir, 'recorder.mjs');
  await writeFile(cli, script);
  const env = {
    ...process.env, OFFICE_CHAT_STATE_DIR: dir, OFFICE_CODEX_BIN: cli,
    OFFICE_CODEX_THREAD_ID: randomUUID(), RECORDER_LOG: join(dir, 'calls'),
  };
  return { cli, env, dispatch: await createChatBridge(env) };
}

test('dois cliques e um reinício enfileiram a tarefa uma única vez no chat vinculado', async t => {
  const { env, dispatch } = await fixture(t, `
    import { appendFile } from 'node:fs/promises';
    await appendFile(process.env.RECORDER_LOG, JSON.stringify(process.argv.slice(2)) + '\\n');
  `);
  const results = await Promise.all([dispatch(plan, task), dispatch(plan, task)]);
  assert.equal(results.filter(r => r.status === 'queued').length, 1);
  assert.ok(results.every(r => r.chatUrl === 'codex://threads/' + env.OFFICE_CODEX_THREAD_ID));
  const restarted = await createChatBridge(env);
  assert.equal((await restarted(plan, task)).status, 'already_started');
  const args = JSON.parse((await readFile(env.RECORDER_LOG, 'utf8')).trim());
  assert.deepEqual(args.slice(0, 4), ['queue', '--thread', env.OFFICE_CODEX_THREAD_ID, '--message']);
  assert.ok(args[4].includes(task.evidence));
  assert.equal(args[5], '--resume');
  assert.ok(args[4].includes(task.title));
  assert.equal((await readFile(env.RECORDER_LOG, 'utf8')).trim().split('\n').length, 1);
});

test('falha antes do envio permite repetir e falha de retomada conserva o recibo', async t => {
  const { cli, dispatch } = await fixture(t, 'process.exit(1)');
  await assert.rejects(dispatch(plan, task));
  await writeFile(cli, 'console.error("warning: could not resume queued thread");');
  assert.equal((await dispatch(plan, task)).status, 'queued_open_chat');
  assert.equal((await dispatch(plan, task)).status, 'queued_open_chat');
});

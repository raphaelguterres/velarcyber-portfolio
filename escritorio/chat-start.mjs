import { execFile } from 'node:child_process';
import { createHash } from 'node:crypto';
import { constants } from 'node:fs';
import { access, mkdir, readFile, rename, stat, unlink, writeFile } from 'node:fs/promises';
import { homedir } from 'node:os';
import { isAbsolute, join } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { promisify } from 'node:util';

const run = promisify(execFile);
const uuid = /^[\da-f]{8}-(?:[\da-f]{4}-){3}[\da-f]{12}$/i;

function userDirectory(env) {
  return env.OFFICE_CHAT_STATE_DIR || join(env.LOCALAPPDATA || join(homedir(), '.local', 'state'), 'velar-office', 'daily-chat');
}

const installation = createHash('sha256').update(fileURLToPath(new URL('./', import.meta.url))).digest('hex');
const bindingName = 'chat-' + installation + '.json';

export async function createChatBridge(env = process.env) {
  const stateDir = userDirectory(env);
  let thread = env.OFFICE_CODEX_THREAD_ID;
  let cli = env.OFFICE_CODEX_BIN;
  if (thread === undefined) {
    try {
      const saved = JSON.parse(await readFile(join(stateDir, bindingName), 'utf8'));
      thread = saved.thread;
      cli ??= saved.cli;
    } catch { return null; }
  }
  if (!uuid.test(thread || '') || !cli || !isAbsolute(cli)) return null;
  const jsCli = /\.[cm]?js$/i.test(cli);
  if (process.platform === 'win32' && !jsCli && !/\.exe$/i.test(cli)) return null;
  try { await access(cli, jsCli ? constants.R_OK : constants.X_OK); } catch { return null; }
  const chatUrl = 'codex://threads/' + thread;

  return async function startTask(plan, task) {
    // Preserve the receipt key already used by real tasks in earlier versions.
    const key = createHash('sha256').update(JSON.stringify([thread, false, plan.date, task.id])).digest('hex');
    const receipt = join(stateDir, key);
    await mkdir(stateDir, { recursive: true, mode: 0o700 });
    try {
      await writeFile(receipt, 'pending', { flag: 'wx', mode: 0o600 });
    } catch (error) {
      if (error.code !== 'EEXIST') throw error;
      const last = await readFile(receipt, 'utf8');
      if (last === 'queued') return { status: 'already_started', chatUrl };
      if (last === 'queued_open_chat' || last === 'check_chat') return { status: last, chatUrl };
      const claim = await stat(receipt);
      return { status: Date.now() - claim.mtimeMs < 35_000 ? 'pending' : 'check_chat', chatUrl };
    }

    const message = [
      'Inicie neste chat a pendência de hoje do meu escritório VELAR.',
      plan.date + ' · ' + task.milestone, 'Pendência do roadmap: ' + task.title,
      ...(task.nextStep ? ['Passo de hoje: ' + task.nextStep] : []),
      'Evidência esperada: ' + task.evidence,
      'Use o projeto como referência e trabalhe na entrega descrita. Registre o resultado verificável e o que ainda precisa do meu aceite.',
    ].join('\n');
    const args = ['queue', '--thread', thread, '--message', message, '--resume'];
    const childEnv = { ...env };
    for (const name of Object.keys(childEnv)) {
      if (/^(?:OFFICE_|VELAR_|CODEX_(?:THREAD|SESSION)_ID$)/i.test(name)) delete childEnv[name];
    }
    let status;
    try {
      const result = await run(jsCli ? process.execPath : cli, jsCli ? [cli, ...args] : args, {
        env: childEnv, windowsHide: true, timeout: 25000, maxBuffer: 65536,
      });
      status = /(?:warn.*resum|resum.*(?:failed|error|unavailable)|(?:failed|could not|unable) to resume)/i.test(result.stderr + '\n' + result.stdout)
        ? 'queued_open_chat' : 'queued';
    } catch (error) {
      // An interrupted process might already have delivered the message.
      if (error.killed || error.signal || error.code === 'ERR_CHILD_PROCESS_STDIO_MAXBUFFER') {
        status = 'check_chat';
      } else {
        await unlink(receipt);
        throw error;
      }
    }
    // Keep the claim in place across clicks, reconnects and restarts.
    await writeFile(receipt + '.tmp', status, { mode: 0o600 });
    await rename(receipt + '.tmp', receipt);
    return { status, chatUrl };
  };
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href && process.argv[2] === '--bind') {
  const cli = process.env.OFFICE_CODEX_BIN;
  const thread = process.env.CODEX_THREAD_ID;
  if (!thread || !cli || !await createChatBridge({ ...process.env, OFFICE_CODEX_THREAD_ID: thread })) {
    throw new Error('Execute no chat de destino com OFFICE_CODEX_BIN apontando para a CLI do Codex.');
  }
  const dir = userDirectory(process.env);
  await mkdir(dir, { recursive: true, mode: 0o700 });
  const path = join(dir, bindingName);
  const temp = path + '.' + process.pid + '.tmp';
  await writeFile(temp, JSON.stringify({ thread, cli }), { mode: 0o600, flag: 'wx' });
  await rename(temp, path);
  console.log('O escritório deste usuário está vinculado ao chat atual.');
}

// Gera uma entrada de usuário para users.json. A senha é lida da entrada padrão
// (nunca de argumentos, que ficam no histórico do shell e na lista de processos).
//   printf '%s' 'senha-longa' | node bin/hash-password.mjs operador viewer

import { hashPassword } from '../lib/auth/passwords.mjs';
import { isRole } from '../lib/auth/roles.mjs';

const [username, role = 'viewer'] = process.argv.slice(2);
if (!username || !/^[a-z][a-z0-9._-]{2,31}$/.test(username) || !isRole(role)) {
  process.stderr.write('Uso: printf "%s" "<senha>" | node bin/hash-password.mjs <usuario> [viewer|operator|admin]\n');
  process.exit(2);
}

const chunks = [];
for await (const chunk of process.stdin) chunks.push(chunk);
const password = Buffer.concat(chunks).toString('utf8').replace(/\r?\n$/, '');

try {
  const hash = await hashPassword(password);
  process.stdout.write(`${JSON.stringify({ username, role, password: hash, disabled: false }, null, 2)}\n`);
} catch (error) {
  process.stderr.write(`${/** @type {Error} */ (error).message}\n`);
  process.exit(1);
}

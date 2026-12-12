import test from 'node:test';
import assert from 'node:assert/strict';
import { hashPassword, isValidHash, passwordPolicyError, verifyPassword } from '../../lib/auth/passwords.mjs';
import { createSessionStore, parseCookies, safeEqual, sessionCookie } from '../../lib/auth/sessions.mjs';
import { hasRole, isRole } from '../../lib/auth/roles.mjs';
import { createUserStore, parseUsers } from '../../lib/auth/users.mjs';

test('scrypt: hash válido, verificação correta e senha errada recusada', async () => {
  const hash = await hashPassword('senha-bem-longa-1', { N: 2 ** 14 });
  assert.ok(isValidHash(hash));
  assert.equal(await verifyPassword('senha-bem-longa-1', hash), true);
  assert.equal(await verifyPassword('senha-bem-longa-2', hash), false);
  assert.equal(await verifyPassword('senha-bem-longa-1', 'scrypt$1$1$1$x$y'), false);
});

test('scrypt: dois hashes da mesma senha usam sais diferentes', async () => {
  const a = await hashPassword('mesma-senha-longa', { N: 2 ** 14 });
  const b = await hashPassword('mesma-senha-longa', { N: 2 ** 14 });
  assert.notEqual(a, b);
});

test('política de senha exige 12 caracteres', () => {
  assert.match(String(passwordPolicyError('curta')), /12/);
  assert.equal(passwordPolicyError('suficientemente-longa'), null);
});

test('hash com parâmetros fracos é inválido', () => {
  assert.equal(isValidHash(`scrypt$1024$8$1$${'a'.repeat(22)}$${'b'.repeat(43)}`), false);
});

test('papéis seguem a hierarquia viewer < operator < admin', () => {
  assert.ok(hasRole('admin', 'viewer'));
  assert.ok(hasRole('operator', 'operator'));
  assert.ok(!hasRole('viewer', 'operator'));
  assert.ok(!hasRole('operator', 'admin'));
  assert.ok(isRole('viewer'));
  assert.ok(!isRole('root'));
});

test('sessões expiram por inatividade e por tempo absoluto', () => {
  let now = 0;
  const store = createSessionStore({ idleMs: 1000, absoluteMs: 5000, now: () => now });
  const session = store.create('ana', 'viewer');
  assert.equal(session.id.length, 43);
  now = 900;
  assert.ok(store.get(session.id));
  now = 1800;
  assert.ok(store.get(session.id), 'acesso a 900 ms renovou a janela ociosa');
  now = 2900;
  assert.equal(store.get(session.id), null);

  const other = store.create('bia', 'viewer');
  for (now = 3000; now < 9000; now += 800) store.get(other.id);
  assert.equal(store.get(other.id), null, 'expira após o limite absoluto mesmo com uso');
});

test('sessão rejeita identificadores malformados', () => {
  const store = createSessionStore({ idleMs: 1000, absoluteMs: 5000 });
  assert.equal(store.get('../../etc/passwd'), null);
  assert.equal(store.get(undefined), null);
});

test('limite de sessões descarta a mais antiga', () => {
  let now = 0;
  const store = createSessionStore({ idleMs: 1e6, absoluteMs: 1e6, maxSessions: 2, now: () => now++ });
  const first = store.create('a1a', 'viewer');
  store.create('b1b', 'viewer');
  store.create('c1c', 'viewer');
  assert.equal(store.get(first.id), null);
});

test('cookie de sessão é HttpOnly e SameSite=Strict', () => {
  const cookie = sessionCookie('abc', { secure: true });
  assert.match(cookie, /HttpOnly/);
  assert.match(cookie, /SameSite=Strict/);
  assert.match(cookie, /Secure/);
  assert.doesNotMatch(sessionCookie('abc', { secure: false }), /Secure/);
  assert.deepEqual(parseCookies('a=1; vcc_session=xyz; a=2'), { a: '1', vcc_session: 'xyz' });
});

test('comparação em tempo constante', () => {
  assert.ok(safeEqual('abc', 'abc'));
  assert.ok(!safeEqual('abc', 'abd'));
  assert.ok(!safeEqual('abc', 'abcd'));
});

test('arquivo de usuários é validado', async () => {
  const password = await hashPassword('senha-bem-longa-1', { N: 2 ** 14 });
  const users = createUserStore(parseUsers({ users: [
    { username: 'ana', role: 'admin', password },
    { username: 'bia', role: 'viewer', password, disabled: true },
  ] }));
  assert.equal(users.find('ana')?.role, 'admin');
  assert.equal(users.find('bia'), null, 'usuário desativado não autentica');
  assert.equal(users.find('ANA'), null);
  assert.throws(() => parseUsers({ users: [{ username: 'x', role: 'admin', password }] }), /Nome de usuário/);
  assert.throws(() => parseUsers({ users: [{ username: 'ana', role: 'root', password }] }), /Papel/);
  assert.throws(() => parseUsers({ users: [{ username: 'ana', role: 'admin', password: 'texto-puro' }] }), /Hash/);
  assert.throws(() => parseUsers({ users: [{ username: 'ana', role: 'admin', password }, { username: 'ana', role: 'admin', password }] }), /duplicado/);
});

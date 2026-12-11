import { execFile } from 'node:child_process';
import { readFile } from 'node:fs/promises';
import { join } from 'node:path';

const host = process.env.OFFICE_SSH_HOST;
const identity = process.env.OFFICE_SSH_IDENTITY;
const user = process.env.OFFICE_SSH_USER || 'velar-admin';
export const vpsConfigured = !!(host || identity);
const ready = !!(identity && /^[A-Za-z0-9][A-Za-z0-9.-]*$/.test(host || '') && /^[a-z_][a-z0-9_-]*$/.test(user));
const script = ready ? await readFile(new URL('./vps-summary.py', import.meta.url)) : null;
const ssh = process.platform === 'win32'
  ? join(process.env.SystemRoot || 'C:\\Windows', 'System32', 'OpenSSH', 'ssh.exe')
  : '/usr/bin/ssh';

let latest;
let nextCheck = 0;

function query() {
  return new Promise((resolve, reject) => {
    const child = execFile(ssh, [
      '-T', '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes', '-o', 'IdentitiesOnly=yes',
      '-o', 'ClearAllForwardings=yes', '-o', 'ConnectTimeout=7',
      '-i', identity, '-l', user, host, '/usr/bin/python3 -I -',
    ], { timeout: 28_000, maxBuffer: 4096, windowsHide: true }, (error, stdout) => {
      if (error) {
        reject(error);
        return;
      }
      try {
        const data = JSON.parse(stdout);
        if (!data || !Number.isSafeInteger(data.now) || data.now <= 0) throw new Error();
        resolve(data);
      } catch (invalid) {
        reject(invalid);
      }
    });
    child.stdin.on('error', () => {});
    child.stdin.end(script);
  });
}

export function vpsSummary() {
  if (ready && Date.now() >= nextCheck) {
    nextCheck = Date.now() + 60_000;
    void query().then(data => {
      latest = { data, receivedAt: performance.now() };
    }).catch(() => {
      // Retain recent readings until their own freshness window expires.
    });
  }
  if (!latest) return {};
  return { ...latest.data, now: latest.data.now * 1000 + performance.now() - latest.receivedAt };
}

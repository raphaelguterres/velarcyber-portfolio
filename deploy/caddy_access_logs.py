#!/usr/bin/env python3
"""Private Caddy access-log rollout. Stage first; apply only the reviewed ID."""
import argparse
import copy
import gzip
import hashlib
import http.client
import json
import os
from pathlib import Path
import shutil
import signal
import socket
import ssl
import subprocess
import sys
import time
import uuid

try:
    import grp
except ImportError:  # Offline contract tests can also run on Windows.
    grp = None

import caddy_candidate as common

BASE = Path('/var/lib/velar-access-logs')
LOG_DIR = Path('/var/log/velar-security')
CONFIG = Path('/srv/velar-institutional/Caddyfile.access-logs')
GID = 20001
GROUP = 'velar-log-readers'
LOGGER = 'http.log.access.velar_access'
ALLOWED = {'ts', 'logger', 'level', 'msg', 'http_status', 'duration', 'size'}
MARKERS = ('velar-log-query-marker', 'velar-log-header-marker', 'velar-log-cookie-marker',
           'velar-log-auth-marker', 'velar-log-path-marker')


def directory(token):
    if not common.TOKEN.fullmatch(token):
        raise ValueError('Invalid change ID')
    result = BASE / token
    if BASE.is_symlink() or result.is_symlink() or result.resolve().parent != BASE.resolve():
        raise RuntimeError('Unsafe state path')
    return result


def config_text(original, interval='24h'):
    header = 'velarcyber.com, www.velarcyber.com {'
    if original.count(header) != 1 or 'log velar_access' in original:
        raise RuntimeError('Unexpected configuration; manual review required')
    if interval not in ('24h', '3s'):
        raise RuntimeError('Unreviewed rotation interval')
    block = '''
    log velar_access {
        output file /var/log/velar-security/access.jsonl {
            mode 0640
            roll_size 2MiB
            roll_interval INTERVAL
            roll_keep 3
            roll_keep_for 72h
        }
        format filter {
            wrap json
            fields {
                request delete
                resp_headers delete
                user_id delete
                bytes_read delete
                err_id delete
                err_trace delete
                status rename http_status
            }
        }
    }
'''.replace('INTERVAL', interval)
    return original.replace(header, header + block, 1)


def provision_directory(path):
    if path.exists() or path.is_symlink():
        raise RuntimeError('Refusing to repurpose an existing log directory')
    path.mkdir(mode=0o2750)
    os.chown(path, 0, GID)
    path.chmod(0o2750)


def validate_logs(path):
    statuses = {}
    count = 0
    for file in sorted(path.iterdir()):
        if file.is_symlink() or not file.is_file() or not file.name.startswith('access'):
            raise RuntimeError('Unexpected log entry')
        metadata = file.stat()
        if (metadata.st_uid != 0 or metadata.st_gid != GID
                or metadata.st_mode & 0o777 not in (0o600, 0o640)):
            raise RuntimeError('Log rotation exposed unexpected owner/group/public permissions')
        opener = gzip.open if file.suffix == '.gz' else open
        with opener(file, 'rt', encoding='utf-8') as stream:
            for line in stream:
                if any(marker in line for marker in MARKERS):
                    raise RuntimeError('Synthetic private value leaked into access log')
                value = json.loads(line)
                if set(value) - ALLOWED or value.get('logger') != LOGGER:
                    raise RuntimeError('Access log contains unreviewed fields or logger')
                if value.get('msg') != 'handled request':
                    raise RuntimeError('Unexpected access log message')
                for key in ('ts', 'duration', 'size', 'http_status'):
                    if type(value.get(key)) not in (int, float):
                        raise RuntimeError('Missing numeric telemetry field')
                status = value['http_status']
                if type(status) is not int or not 100 <= status <= 599:
                    raise RuntimeError('Invalid HTTP status')
                statuses[str(status)] = statuses.get(str(status), 0) + 1
                count += 1
    active = path / 'access.jsonl'
    stat = active.stat()
    if stat.st_uid != 0 or stat.st_gid != GID or stat.st_mode & 0o777 != 0o640:
        raise RuntimeError('Active log ownership/mode differs from reviewed policy')
    return {'events': count, 'statuses': statuses, 'active_mode': '0640', 'active_gid': GID,
            'files': len(list(path.iterdir()))}


def reader_check(image, path, allowed=True):
    # The actual portal image/UID reads the directory, not a synthetic host root.
    code = r'''
const fs=require('node:fs');
const p='/var/log/velar-security/access.jsonl';
const expected=process.argv[1]==='allowed';
let canRead=false;try {fs.readFileSync(p);canRead=true;}catch(e){if(e.code!=='EACCES')throw e;}
if(canRead!==expected)throw Error('Reader group boundary failed');
if(expected){let denied=false;try{fs.openSync(p,'a');}catch(e){denied=['EROFS','EACCES','EPERM'].includes(e.code);}
if(!denied)throw Error('Read-only mount permitted a write');}
console.log(JSON.stringify({readAllowed:canRead,writeDenied:true}));
'''
    command = ['docker', 'run', '--rm', '--network', 'none', '--read-only', '--cap-drop', 'ALL',
               '--security-opt', 'no-new-privileges:true', '--user', '1000:1000',
               '--pids-limit', '40', '--memory', '96m',
               '--mount', f'type=bind,src={path},dst=/var/log/velar-security,readonly']
    if allowed:
        command += ['--group-add', str(GID)]
    command += ['--entrypoint', 'node', image, '-e', code, 'allowed' if allowed else 'denied']
    return json.loads(common.run(command))


def request(port, missing=False, failing=False):
    context = ssl.create_default_context()
    connection = http.client.HTTPSConnection(common.HOSTS[0], port, timeout=5, context=context)
    connection._create_connection = lambda addr, timeout, source_address=None: socket.create_connection(('127.0.0.1', port), timeout)
    path = '/velar-log-path-marker' if missing else '/'
    if failing:
        path = '/velar-log-path-marker-failure'
    connection.request('GET', path + '?probe=velar-log-query-marker', headers={
        'Host': common.HOSTS[0], 'X-Velar-Lab': 'velar-log-header-marker',
        'Cookie': 'test=velar-log-cookie-marker', 'Authorization': 'Bearer velar-log-auth-marker'})
    response = connection.getresponse()
    status = response.status
    response.read()
    connection.close()
    return status


def adapt(image, file):
    return json.loads(common.run(['docker', 'run', '--rm', '--network', 'none',
        '--mount', f'type=bind,src={file},dst=/etc/caddy/Caddyfile,readonly', image,
        'caddy', 'adapt', '--config', '/etc/caddy/Caddyfile', '--adapter', 'caddyfile']))


def stage():
    live = common.inspect(common.LIVE)
    mounts = common.expected_topology(live)
    baseline = common.healthy()
    original = common.CONFIG.read_text()
    portal_image = common.inspect('velar-portal-1')['Image']
    try:
        if grp.getgrgid(GID).gr_name != GROUP:
            raise RuntimeError('Planned log-reader GID already belongs to another group')
    except KeyError:
        pass
    token = time.strftime('%Y%m%dT%H%M%SZ', time.gmtime()) + '-' + uuid.uuid4().hex[:8]
    root = directory(token)
    common.private_dir(root)
    work = root / 'private-stage'
    common.private_dir(work)
    for part in ('data', 'config'):
        common.private_dir(work / part)
    logs = work / 'logs'
    provision_directory(logs)
    candidate_file = root / 'Caddyfile.candidate'
    candidate_file.write_text(config_text(original))
    candidate_file.chmod(0o600)
    name = 'velar-access-stage-' + token.lower()
    created = False
    try:
        testfile = work / 'Caddyfile'
        testfile.write_text(config_text(original, interval='3s'))
        adapted = adapt(live['Image'], testfile)
        adapt(live['Image'], candidate_file)  # Validate the actual 24h production variant too.
        certs = []
        source = Path(mounts['/data']['Source']) / 'caddy/certificates'
        for host in common.HOSTS:
            certificates = list(source.glob('*/' + host + '/' + host + '.crt'))
            if len(certificates) != 1:
                raise RuntimeError('Expected one reviewed certificate per hostname')
            for suffix in ('.crt', '.key'):
                target = work / 'data' / (host + suffix)
                shutil.copyfile(certificates[0].with_suffix(suffix), target)
                target.chmod(0o600)
            certs.append({'certificate': '/data/' + host + '.crt', 'key': '/data/' + host + '.key'})
        with socket.socket() as listener:
            listener.bind(('127.0.0.1', 0))
            port = listener.getsockname()[1]
        adapted['admin'] = {'disabled': True, 'config': {'persist': False}}
        servers = adapted['apps']['http']['servers']
        if len(servers) != 1:
            raise RuntimeError('Unexpected HTTP server count')
        server = next(iter(servers.values()))
        server.update(listen=[f'127.0.0.1:{port}'], automatic_https={'disable': True}, tls_connection_policies=[{}])
        # Only the isolated loopback configuration has this synthetic failure path.
        server['routes'].insert(0, {'match': [{'path': ['/velar-log-path-marker-failure']}],
                                   'handle': [{'handler': 'reverse_proxy', 'upstreams': [{'dial': '127.0.0.1:1'}]}],
                                   'terminal': True})
        adapted['apps']['tls'] = {'certificates': {'load_files': certs}}
        common.write_json(work / 'stage.json', adapted)
        command = ['docker', 'run', '-d', '--name', name, '--network', 'host', '--read-only',
                   '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges:true',
                   '--pids-limit', '128', '--memory', '192m', '--cpus', '0.5',
                   '--mount', f'type=bind,src={work / "data"},dst=/data',
                   '--mount', f'type=bind,src={work / "config"},dst=/config',
                   '--mount', f'type=bind,src={logs},dst=/var/log/velar-security',
                   '--mount', f'type=bind,src={work / "stage.json"},dst=/etc/caddy/stage.json,readonly',
                   live['Image'], 'caddy', 'run', '--config', '/etc/caddy/stage.json']
        common.run(command)
        created = True
        common.compare_health(baseline, common.wait_healthy(port))
        if request(port) != 200 or request(port, missing=True) != 404:
            raise RuntimeError('Synthetic privacy request failed')
        if request(port, failing=True) != 502:
            raise RuntimeError('Synthetic failure request did not produce 502')
        before = (logs / 'access.jsonl').stat().st_ino
        before_reader = reader_check(portal_image, logs)
        unauthorized = reader_check(portal_image, logs, allowed=False)
        time.sleep(3.2)
        if request(port) != 200 or request(port, failing=True) != 502:
            raise RuntimeError('Post-rotation request failed')
        after = (logs / 'access.jsonl').stat().st_ino
        if before == after:
            raise RuntimeError('Rotation did not replace the active inode')
        after_reader = reader_check(portal_image, logs)
        summary = validate_logs(logs)
        if summary['files'] < 2 or not {'200', '404', '502'} <= summary['statuses'].keys():
            raise RuntimeError('Missing rotated access events')
        common.compare_health(baseline, common.healthy())
        evidence = {'id': token, 'timestamp_utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
                    'image_id': live['Image'], 'previous_container_id': live['Id'],
                    'previous_config_sha256': common.file_hash(common.CONFIG),
                    'candidate_config_sha256': common.file_hash(candidate_file),
                    'baseline': baseline, 'rotation_changed_inode': True, 'privacy': summary,
                    'reader_before': before_reader, 'reader_after': after_reader,
                    'reader_without_group': unauthorized,
                    'production_unchanged': True, 'gid': GID,
                    'production_roll_size_mib': 2, 'production_roll_keep': 3,
                    'production_roll_interval': '24h', 'production_retention': '72h'}
        common.write_json(root / 'stage-result.json', evidence)
        print(json.dumps(evidence))
    except BaseException:
        if created:
            output = subprocess.run(['docker', 'logs', '--tail', '20', name], capture_output=True, text=True)
            (root / 'diagnostic-private.log').write_text(output.stdout + output.stderr)
            (root / 'diagnostic-private.log').chmod(0o600)
        raise
    finally:
        if created:
            common.run(['docker', 'rm', '-f', name])
        if work.resolve().parent == root.resolve() and work.name == 'private-stage':
            shutil.rmtree(work)


def rollback(token, automatic=False):
    root = directory(token)
    record = json.loads((root / 'promotion.json').read_text())
    if automatic and record.get('state') == 'healthy':
        return
    output = subprocess.run(['docker', 'inspect', common.LIVE], capture_output=True, text=True)
    current = json.loads(output.stdout)[0] if output.returncode == 0 else None
    if current and current['Id'] == record['previous_container_id']:
        if not current['State']['Running']:
            common.run(['docker', 'start', common.LIVE])
    else:
        old = common.inspect(record['previous_container'])
        if old['Id'] != record['previous_container_id']:
            raise RuntimeError('Rollback container identity mismatch')
        if current:
            if ((current['Config'].get('Labels') or {}).get('velar.access.change') != token
                    or current['Image'] != record['image_id']
                    or current['Id'] != record.get('candidate_container_id', current['Id'])):
                raise RuntimeError('Unexpected live proxy; refusing rollback removal')
            common.run(['docker', 'rm', '-f', common.LIVE])
        common.run(['docker', 'rename', record['previous_container'], common.LIVE])
        common.run(['docker', 'start', common.LIVE])
    common.compare_health(record['baseline'], common.wait_healthy())
    record['state'] = 'rolled_back'
    common.write_json(root / 'promotion.json', record)
    print(json.dumps({'id': token, 'state': 'rolled_back', 'logs_directory_retained_private': True}))


def apply_locked(token):
    root = directory(token)
    evidence = json.loads((root / 'stage-result.json').read_text())
    live = common.inspect(common.LIVE)
    common.expected_topology(live)
    candidate = root / 'Caddyfile.candidate'
    if (live['Id'] != evidence['previous_container_id'] or live['Image'] != evidence['image_id']
            or common.file_hash(common.CONFIG) != evidence['previous_config_sha256']
            or common.file_hash(candidate) != evidence['candidate_config_sha256']):
        raise RuntimeError('Drift since reviewed rehearsal')
    if (root / 'promotion.json').exists() or CONFIG.exists() or CONFIG.is_symlink():
        raise RuntimeError('Change already used or candidate configuration path occupied')
    common.compare_health(evidence['baseline'], common.healthy())
    try:
        group = grp.getgrgid(GID)
        if group.gr_name != GROUP:
            raise RuntimeError('Reader GID occupied by another group')
    except KeyError:
        common.run(['groupadd', '--system', '--gid', str(GID), GROUP])
    provision_directory(LOG_DIR)
    shutil.copyfile(candidate, CONFIG)
    CONFIG.chmod(0o640)
    old = 'velar-proxy-before-logs-' + token.lower()
    record = dict(evidence, state='prepared', previous_container=old)
    common.write_json(root / 'promotion.json', record)
    helper = Path(__file__).resolve()
    if helper.stat().st_uid != 0 or helper.stat().st_mode & 0o022:
        raise RuntimeError('Install helper root-owned without group/other write')
    guard = 'velar-access-rollback-' + token.lower()
    common.run(['systemd-run', '--unit', guard, '--on-active=180s', '/usr/bin/python3', str(helper),
                'rollback', '--change-id', token, '--automatic'])
    stopped = renamed = False
    try:
        common.run(['docker', 'stop', '--time', '10', common.LIVE])
        stopped = True
        common.run(['docker', 'rename', common.LIVE, old])
        renamed = True
        command = ['docker', 'run', '-d', '--name', common.LIVE, '--network', 'host',
                   '--restart', 'unless-stopped', '--pids-limit', '128',
                   '--label', 'velar.access.change=' + token,
                   '--mount', f'type=bind,src={CONFIG},dst=/etc/caddy/Caddyfile,readonly',
                   '--mount', 'type=volume,src=velar_caddy_data,dst=/data',
                   '--mount', 'type=volume,src=velar_caddy_config,dst=/config',
                   '--mount', f'type=bind,src={LOG_DIR},dst=/var/log/velar-security']
        defaults = common.inspect(live['Image'])['Config'].get('Env', [])
        overrides = [v for v in live['Config'].get('Env', []) if v not in defaults]
        if any('\n' in v or '\r' in v for v in overrides):
            raise RuntimeError('Multiline environment requires review')
        if overrides:
            envfile = root / 'environment-private.env'
            envfile.write_text('\n'.join(overrides) + '\n')
            envfile.chmod(0o600)
            command += ['--env-file', str(envfile)]
        log = live['HostConfig']['LogConfig']
        command += ['--log-driver', log['Type']]
        for key, value in log.get('Config', {}).items():
            command += ['--log-opt', key + '=' + value]
        command += [live['Image']] + live['Config']['Cmd']
        record['candidate_container_id'] = common.run(command).strip()
        common.write_json(root / 'promotion.json', record)
        health = common.wait_healthy()
        common.compare_health(evidence['baseline'], health)
        if request(443) != 200:
            raise RuntimeError('Production privacy probe failed')
        summary = validate_logs(LOG_DIR)
        public = common.fetch(common.HOSTS[0], local=False)
        if public['status'] != 200:
            raise RuntimeError('Public Cloudflare route failed')
        record.update(state='healthy', production_health=health, privacy=summary,
                      public_status=public['status'], promoted_at_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()))
        common.write_json(root / 'promotion.json', record)
        subprocess.run(['systemctl', 'stop', guard + '.timer'], capture_output=True)
        print(json.dumps({'id': token, 'state': 'healthy', 'events': summary['events'],
                          'gid': GID, 'log_path': str(LOG_DIR / 'access.jsonl'),
                          'rollback_container': old, 'public_status': public['status']}))
    except BaseException:
        if renamed:
            rollback(token)
        elif stopped:
            common.run(['docker', 'start', common.LIVE])
            common.compare_health(evidence['baseline'], common.wait_healthy())
        raise


def apply(token):
    import fcntl
    # Share the image-rollout lock; two helpers must not replace the same proxy.
    common.private_dir(common.BASE)
    with (common.BASE / 'promotion.lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError('Another logging promotion is active') from None
        apply_locked(token)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='action', required=True)
    sub.add_parser('stage')
    sub.add_parser('apply').add_argument('--change-id', required=True)
    recovery = sub.add_parser('rollback')
    recovery.add_argument('--change-id', required=True)
    recovery.add_argument('--automatic', action='store_true')
    args = parser.parse_args()
    if os.geteuid() != 0:
        raise RuntimeError('Run as root on the VPS')
    os.umask(0o077)
    common.private_dir(BASE)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    if args.action == 'stage':
        stage()
    elif args.action == 'apply':
        apply(args.change_id)
    else:
        rollback(args.change_id, args.automatic)


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        print(type(exc).__name__ + ': ' + str(exc), file=sys.stderr)
        sys.exit(1)

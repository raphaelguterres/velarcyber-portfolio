#!/usr/bin/env python3
"""Root-only Caddy rehearsal and guarded replacement; no registry credentials.

Run on the VPS. `stage` never stops production. `promote` requires the exact
successful stage record and installs a systemd dead-man rollback before stopping
the old proxy. Neither action prints configuration, certificates or raw logs.
"""
import argparse
import copy
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import shutil
import signal
import socket
import ssl
import subprocess
import sys
import tarfile
import tempfile
import time
import uuid

BASE = Path('/var/lib/velar-caddy-change')
CONFIG = Path('/srv/velar-institutional/Caddyfile')
LIVE = 'velar-public-proxy'
HOSTS = ('velarcyber.com', 'www.velarcyber.com')
SHA = re.compile(r'^sha256:[a-f0-9]{64}$')
TOKEN = re.compile(r'^\d{8}T\d{6}Z-[a-f0-9]{8}$')


def run(args, *, timeout=60, input=None):
    try:
        result = subprocess.run(args, input=input, text=True, capture_output=True,
                                timeout=timeout, check=False)
    except (subprocess.TimeoutExpired, OSError) as exc:
        raise RuntimeError('Command could not complete: ' + args[0] + ' ' + args[1]) from None
    if result.returncode:
        # Docker diagnostics can contain configuration values; preserve privately.
        raise RuntimeError('Command failed: ' + args[0] + ' ' + args[1])
    return result.stdout


def write_json(path, obj):
    # Recovery must see either the previous complete record or the new one.
    descriptor, temporary = tempfile.mkstemp(prefix='.state-', dir=path.parent)
    try:
        with os.fdopen(descriptor, 'w', encoding='utf-8') as stream:
            stream.write(json.dumps(obj, indent=2) + '\n')
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(temporary, 0o600)
        os.replace(temporary, path)
        if os.name == 'posix':
            folder = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(folder)
            finally:
                os.close(folder)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def file_hash(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def inspect(name):
    return json.loads(run(['docker', 'inspect', name]))[0]


def state_dir(token):
    if not TOKEN.fullmatch(token):
        raise ValueError('Invalid change ID')
    path = BASE / token
    if BASE.is_symlink() or path.is_symlink() or path.resolve().parent != BASE.resolve():
        raise ValueError('Unsafe change directory')
    return path


def private_dir(path):
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    if path.is_symlink() or path.stat().st_uid != 0:
        raise RuntimeError('State directory must be owned by root and not symlinked')
    path.chmod(0o700)


def expected_topology(container):
    if not container['State']['Running']:
        raise RuntimeError('Production is not running')
    if container['HostConfig']['NetworkMode'] != 'host':
        raise RuntimeError('Unexpected production network')
    mounts = {m['Destination']: m for m in container['Mounts']}
    expected = {'/data': 'velar_caddy_data', '/config': 'velar_caddy_config'}
    if set(mounts) != {'/data', '/config', '/etc/caddy/Caddyfile'}:
        raise RuntimeError('Unreviewed production mounts')
    for dest, name in expected.items():
        if mounts[dest].get('Name') != name or mounts[dest]['Type'] != 'volume':
            raise RuntimeError('Unreviewed production volume')
    if (mounts['/etc/caddy/Caddyfile']['Source'] != str(CONFIG)
            or mounts['/etc/caddy/Caddyfile']['RW']):
        raise RuntimeError('Unexpected configuration mount')
    if CONFIG.is_symlink() or not CONFIG.is_file():
        raise RuntimeError('Configuration is not a regular file')
    if container['Config']['Cmd'] != ['caddy', 'run', '--config', '/etc/caddy/Caddyfile', '--adapter', 'caddyfile']:
        raise RuntimeError('Unreviewed proxy command')
    hc = container['HostConfig']
    if (hc.get('Privileged') or hc.get('Devices') or hc.get('Binds') and len(hc['Binds']) != 3
            or hc.get('CapAdd') or hc.get('CapDrop') or hc.get('SecurityOpt')
            or hc.get('ReadonlyRootfs') or hc.get('Memory') or hc.get('Ulimits')):
        raise RuntimeError('Production security options changed; review clone logic')
    if container['Config'].get('User') or hc.get('PidsLimit') != 128:
        raise RuntimeError('Production identity or PID limit changed')
    if hc['RestartPolicy']['Name'] != 'unless-stopped':
        raise RuntimeError('Unexpected restart policy')
    return mounts


def fetch(host, port=443, path='/', local=True):
    context = ssl.create_default_context()
    con = http.client.HTTPSConnection(host, port=port, timeout=8, context=context)
    if local:
        con._create_connection = lambda addr, timeout, source_address=None: socket.create_connection(('127.0.0.1', port), timeout)
    con.connect()
    fingerprint = hashlib.sha256(con.sock.getpeercert(binary_form=True)).hexdigest()
    con.request('GET', path, headers={'Host': host, 'X-Velar-Lab': 'velar-stage-header-marker'})
    response = con.getresponse()
    body = response.read(2 * 1024 * 1024 + 1)
    if len(body) > 2 * 1024 * 1024:
        raise RuntimeError('Response exceeded expected size')
    result = {'status': response.status, 'body_sha256': hashlib.sha256(body).hexdigest(),
              'cert_sha256': fingerprint, 'nosniff': response.getheader('X-Content-Type-Options') == 'nosniff'}
    con.close()
    return result


def healthy(port=443):
    results = {}
    for host in HOSTS:
        results[host] = fetch(host, port, '/?probe=velar-stage-query-marker')
        if results[host]['status'] != 200 or not results[host]['nosniff']:
            raise RuntimeError('HTTPS site health failed')
    results['lead_health'] = fetch(HOSTS[0], port, '/api/lead/health')
    if results['lead_health']['status'] != 200:
        raise RuntimeError('Lead health route failed')
    results['missing'] = fetch(HOSTS[0], port, '/__velar_stage_missing__')
    if results['missing']['status'] != 404:
        raise RuntimeError('Missing route check failed')
    return results


def wait_healthy(port=443):
    deadline = time.monotonic() + 45
    for attempt in range(15):
        try:
            return healthy(port)
        except (OSError, http.client.HTTPException, RuntimeError):
            if attempt == 14 or time.monotonic() >= deadline:
                raise
            time.sleep(1)


def compare_health(baseline, result):
    for host in HOSTS:
        if result[host] != baseline[host]:
            raise RuntimeError('Site, headers or certificate changed unexpectedly')
    # Health JSON can include timestamps; only assert status and verified TLS.
    if result['lead_health']['status'] != baseline['lead_health']['status']:
        raise RuntimeError('Lead health changed')


def archive_identity(archive, config_digest):
    """Verify the Docker export's config, uncompressed layers and OCI manifest.

    Docker classic identifies an image by config digest. Containerd image stores
    may identify this same export by its OCI manifest digest instead. Neither is
    necessarily the registry manifest digest (registry layers are compressed).
    """
    with tarfile.open(archive, 'r:*') as tar:
        members = tar.getmembers()
        if len(members) > 1000 or len({m.name for m in members}) != len(members):
            raise RuntimeError('Ambiguous or oversized archive member list')
        def read(name, limit=1024 * 1024):
            member = tar.getmember(name)
            if not member.isfile() or member.size > limit:
                raise RuntimeError('Invalid archive metadata member')
            return tar.extractfile(member).read()
        manifest = json.loads(read('manifest.json'))
        if len(manifest) != 1:
            raise RuntimeError('Expected exactly one exported image')
        export = manifest[0]
        config_path = 'blobs/sha256/' + config_digest.removeprefix('sha256:')
        if export.get('Config') != config_path:
            raise RuntimeError('Archive config mapping differs from CI evidence')
        config_raw = read(config_path)
        if 'sha256:' + hashlib.sha256(config_raw).hexdigest() != config_digest:
            raise RuntimeError('Archive config content hash mismatch')
        config = json.loads(config_raw)
        layers = config['rootfs']['diff_ids']
        if not 1 <= len(layers) <= 40 or len(export['Layers']) != len(layers):
            raise RuntimeError('Unexpected layer inventory')
        for name, expected in zip(export['Layers'], layers):
            if not SHA.fullmatch(expected) or name != 'blobs/sha256/' + expected[7:]:
                raise RuntimeError('Archive layer mapping mismatch')
            member = tar.getmember(name)
            if not member.isfile() or member.size > 512 * 1024 * 1024:
                raise RuntimeError('Unexpected exported layer size/type')
            h = hashlib.sha256()
            with tar.extractfile(member) as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b''):
                    h.update(chunk)
            if 'sha256:' + h.hexdigest() != expected:
                raise RuntimeError('Archive layer content hash mismatch')
        index = json.loads(read('index.json'))
        if len(index.get('manifests', [])) != 1:
            raise RuntimeError('Expected one OCI export manifest')
        descriptor = index['manifests'][0]
        digest = descriptor['digest']
        if not SHA.fullmatch(digest):
            raise RuntimeError('Invalid OCI export manifest digest')
        raw = read('blobs/sha256/' + digest[7:])
        if 'sha256:' + hashlib.sha256(raw).hexdigest() != digest or len(raw) != descriptor['size']:
            raise RuntimeError('OCI export manifest content hash mismatch')
        oci = json.loads(raw)
        if oci['config']['digest'] != config_digest or oci['config']['size'] != len(config_raw):
            raise RuntimeError('OCI manifest config mapping mismatch')
        if [layer['digest'] for layer in oci['layers']] != layers:
            raise RuntimeError('OCI manifest layer mapping mismatch')
        for layer, name in zip(oci['layers'], export['Layers']):
            if layer['mediaType'] != 'application/vnd.oci.image.layer.v1.tar' or layer['size'] != tar.getmember(name).size:
                raise RuntimeError('OCI exported layer format/size mismatch')
        return {'config_digest': config_digest, 'manifest_digest': digest,
                'diff_ids': layers, 'config': config}


def import_image(args):
    if not SHA.fullmatch(args.image_id):
        raise ValueError('Expected immutable Docker image ID')
    mapping = None
    if args.archive:
        source = Path(args.archive)
        if not re.fullmatch('[a-f0-9]{64}', args.archive_sha256 or ''):
            raise ValueError('Archive checksum required')
        if source.is_symlink() or not source.is_file() or source.stat().st_size > 512 * 1024 * 1024:
            raise RuntimeError('Archive must be a regular file no larger than 512 MiB')
        if file_hash(source) != args.archive_sha256:
            raise RuntimeError('Archive checksum mismatch')
        # Load a verified root-only copy; a user-writable upload cannot change
        # between checksum verification and Docker reading the archive.
        with tempfile.TemporaryDirectory(prefix='import-', dir=BASE) as folder:
            archive = Path(folder) / 'image.tar'
            shutil.copyfile(source, archive)
            archive.chmod(0o600)
            if file_hash(archive) != args.archive_sha256:
                raise RuntimeError('Archive changed during protected copy')
            mapping = archive_identity(archive, args.image_id)
            run(['docker', 'load', '--input', str(archive)], timeout=180)
    elif not args.baseline_only:
        raise RuntimeError('Candidate requires the authenticated CI archive')
    identities = [args.image_id]
    if mapping:
        identities.append(mapping['manifest_digest'])
    image = None
    for identity in identities:
        try:
            image = inspect(identity)
            break
        except RuntimeError:
            continue
    if not image or image['Id'] not in identities or image.get('Architecture') != 'amd64' or image.get('Os') != 'linux':
        raise RuntimeError('Candidate image identity/platform mismatch')
    if mapping:
        if image['RootFS']['Layers'] != mapping['diff_ids']:
            raise RuntimeError('Runtime layers differ from the verified archive')
        for key in ('Env', 'Cmd', 'Entrypoint', 'User', 'WorkingDir', 'Labels'):
            if image['Config'].get(key) != mapping['config']['config'].get(key):
                raise RuntimeError('Runtime image configuration differs from verified archive')
        image['ValidatedConfigDigest'] = mapping['config_digest']
        image['ValidatedArchiveManifest'] = mapping['manifest_digest']
    if not args.baseline_only:
        if not re.fullmatch(r'ghcr\.io/raphaelguterres/velar-caddy-sec001@sha256:[a-f0-9]{64}', args.registry_ref or ''):
            raise ValueError('Expected reviewed private registry digest')
        info = run(['docker', 'run', '--rm', '--network', 'none', image['Id'], 'caddy', 'build-info'])
        if not re.search(r'golang.org/x/net\s+v0\.62\.0(?:\s|$)', info):
            raise RuntimeError('Corrected x/net dependency not found')
    return image


def stage_config(config, port, certs, broken=False):
    result = copy.deepcopy(config)
    result['admin'] = {'disabled': True, 'config': {'persist': False}}
    servers = result['apps']['http']['servers']
    if len(servers) != 1:
        raise RuntimeError('Expected exactly one reviewed HTTP server')
    server = next(iter(servers.values()))
    server['listen'] = [f'127.0.0.1:{port}']
    server['automatic_https'] = {'disable': True}
    server['tls_connection_policies'] = [{}]
    server['logs'] = {'default_logger_name': 'velar_stage'}
    result['apps']['tls'] = {'certificates': {'load_files': certs}}
    result['logging'] = {'logs': {'velar_stage': {
        'writer': {'output': 'file', 'filename': '/data/access.jsonl', 'mode': '0600',
                   'roll_size_mb': 2, 'roll_keep': 1},
        'encoder': {'format': 'filter', 'wrap': {'format': 'json'}, 'fields': {
            'request': {'filter': 'delete'}, 'resp_headers': {'filter': 'delete'},
            'user_id': {'filter': 'delete'}, 'status': {'filter': 'rename', 'name': 'http_status'}}},
        'include': ['http.log.access.velar_stage']}}}
    if broken:
        def change(obj):
            if isinstance(obj, dict):
                if obj.get('handler') == 'reverse_proxy':
                    obj['upstreams'] = [{'dial': '127.0.0.1:1'}]
                for value in obj.values():
                    change(value)
            elif isinstance(obj, list):
                for value in obj:
                    change(value)
        change(server['routes'])
    return result


def stage(args):
    candidate = import_image(args)
    candidate_id = candidate['Id']
    live = inspect(LIVE)
    mounts = expected_topology(live)
    baseline = healthy()
    token = time.strftime('%Y%m%dT%H%M%SZ', time.gmtime()) + '-' + uuid.uuid4().hex[:8]
    root = state_dir(token)
    private_dir(root)
    work = root / 'private-stage'
    private_dir(work)
    private_dir(work / 'data')
    private_dir(work / 'config')
    name = 'velar-caddy-stage-' + token.lower()
    created = False
    try:
        certs = []
        source = Path(mounts['/data']['Source']) / 'caddy/certificates'
        for host in HOSTS:
            paths = list(source.glob('*/' + host + '/' + host + '.crt'))
            if len(paths) != 1:
                raise RuntimeError('Expected one existing certificate per hostname')
            for suffix in ('.crt', '.key'):
                target = work / 'data' / (host + suffix)
                shutil.copyfile(paths[0].with_suffix(suffix), target)
                target.chmod(0o600)
            certs.append({'certificate': '/data/' + host + '.crt', 'key': '/data/' + host + '.key'})
        config = json.loads(run(['docker', 'exec', LIVE, 'caddy', 'adapt', '--config', '/etc/caddy/Caddyfile', '--adapter', 'caddyfile']))
        with socket.socket() as listener:
            listener.bind(('127.0.0.1', 0))
            port = listener.getsockname()[1]
        outcomes = {}
        def launch(image, broken=False):
            nonlocal created
            write_json(work / 'stage.json', stage_config(config, port, certs, broken))
            cmd = ['docker', 'run', '-d', '--name', name, '--network', 'host',
                   '--read-only', '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges:true',
                   '--pids-limit', '128', '--memory', '192m', '--cpus', '0.5',
                   '--mount', f'type=bind,src={work / "data"},dst=/data',
                   '--mount', f'type=bind,src={work / "config"},dst=/config',
                   '--mount', f'type=bind,src={work / "stage.json"},dst=/etc/caddy/stage.json,readonly',
                   image, 'caddy', 'run', '--config', '/etc/caddy/stage.json']
            run(cmd)
            created = True
        def remove():
            nonlocal created
            run(['docker', 'rm', '-f', name])
            created = False
        for label, image in [('previous', live['Image']), ('candidate', candidate_id)]:
            launch(image)
            outcomes[label] = wait_healthy(port)
            compare_health(baseline, outcomes[label])
            remove()
        launch(candidate_id, broken=True)
        for attempt in range(15):
            try:
                failure = fetch(HOSTS[0], port)
                if failure['status'] != 502 or failure['cert_sha256'] != baseline[HOSTS[0]]['cert_sha256']:
                    raise RuntimeError('Failure injection did not produce verified HTTPS 502')
                break
            except (OSError, http.client.HTTPException):
                if attempt == 14:
                    raise
                time.sleep(1)
        outcomes['injected_failure'] = failure
        remove()
        launch(live['Image'])
        outcomes['rollback'] = wait_healthy(port)
        compare_health(baseline, outcomes['rollback'])
        remove()
        raw = (work / 'data/access.jsonl').read_text()
        events = [json.loads(line) for line in raw.splitlines()]
        if any(marker in raw for marker in ('velar-stage-header-marker', 'velar-stage-query-marker')):
            raise RuntimeError('Sensitive marker leaked to access log')
        if any(any(k in event for k in ('request', 'resp_headers', 'user_id')) for event in events):
            raise RuntimeError('Sensitive field in access log')
        if not {200, 404, 502}.issubset({e.get('http_status') for e in events}):
            raise RuntimeError('Missing expected access-log status')
        compare_health(baseline, healthy())
        evidence = {'id': token, 'eligible_for_promotion': not args.baseline_only,
                    'timestamp_utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
                    'previous_image_id': live['Image'], 'candidate_image_id': candidate_id,
                    'candidate_config_digest': candidate.get('ValidatedConfigDigest'),
                    'archive_manifest_digest': candidate.get('ValidatedArchiveManifest'),
                    'registry_ref': args.registry_ref, 'archive_sha256': args.archive_sha256,
                    'config_sha256': file_hash(CONFIG), 'baseline': baseline, 'outcomes': outcomes,
                    'sanitized_event_count': len(events), 'production_unchanged': True}
        write_json(root / 'stage-result.json', evidence)
        print(json.dumps(evidence))
    except BaseException:
        if created:
            diagnostics = subprocess.run(['docker', 'logs', '--tail', '20', name], capture_output=True, text=True)
            (root / 'diagnostic-private.log').write_text(diagnostics.stdout + diagnostics.stderr)
            (root / 'diagnostic-private.log').chmod(0o600)
        raise
    finally:
        if created:
            run(['docker', 'rm', '-f', name])
        # Only this operation's generated root-owned directory is removed.
        if work.resolve().parent == root.resolve() and work.name == 'private-stage':
            shutil.rmtree(work)


def rollback(token, automatic=False):
    root = state_dir(token)
    record = json.loads((root / 'promotion.json').read_text())
    if record.get('state') == 'healthy' and automatic:
        return
    old = record['previous_container']
    if old != 'velar-caddy-previous-' + token.lower():
        raise RuntimeError('Invalid rollback container identity')
    current = subprocess.run(['docker', 'inspect', LIVE], capture_output=True, text=True)
    active = json.loads(current.stdout)[0] if current.returncode == 0 else None
    # Covers interruption between stopping production and renaming it, as well as
    # repeated recovery calls after the previous proxy has already been restored.
    if active and active['Id'] == record['previous_container_id']:
        if not active['State']['Running']:
            run(['docker', 'start', LIVE])
        compare_health(record['baseline'], wait_healthy())
        record['state'] = 'rolled_back'
        write_json(root / 'promotion.json', record)
        return
    previous = inspect(old)
    if previous['Id'] != record['previous_container_id']:
        raise RuntimeError('Previous container identity mismatch')
    if current.returncode == 0:
        if active['Image'] != record['candidate_image_id']:
            raise RuntimeError('Unexpected active proxy; refusing removal')
        if (active['Config'].get('Labels', {}).get('velar.security.change') != token
                or record.get('candidate_container_id', active['Id']) != active['Id']):
            raise RuntimeError('Candidate container identity mismatch')
        run(['docker', 'rm', '-f', LIVE])
    run(['docker', 'rename', old, LIVE])
    run(['docker', 'start', LIVE])
    compare_health(record['baseline'], wait_healthy())
    record['state'] = 'rolled_back'
    write_json(root / 'promotion.json', record)
    print(json.dumps({'id': token, 'state': 'rolled_back', 'verified_https': True}))


def arm_guard(token, guard):
    script = Path(__file__).resolve()
    if script.stat().st_uid != 0 or script.stat().st_mode & 0o022:
        raise RuntimeError('Install helper root-owned and not writable by group/others')
    run(['systemd-run', '--unit', guard, '--on-active=180s', '/usr/bin/python3', str(script),
         'rollback', '--change-id', token, '--automatic'])


def promote_locked(args):
    root = state_dir(args.change_id)
    evidence = json.loads((root / 'stage-result.json').read_text())
    if not evidence['eligible_for_promotion']:
        raise RuntimeError('Baseline-only rehearsal cannot authorize promotion')
    live = inspect(LIVE)
    mounts = expected_topology(live)
    if live['Image'] != evidence['previous_image_id'] or file_hash(CONFIG) != evidence['config_sha256']:
        raise RuntimeError('Production drift since rehearsal')
    if (root / 'promotion.json').exists():
        raise RuntimeError('Change ID already used for promotion')
    compare_health(evidence['baseline'], healthy())
    snapshot = root / 'rollback-private'
    private_dir(snapshot)
    shutil.copyfile(CONFIG, snapshot / 'Caddyfile')
    (snapshot / 'Caddyfile').chmod(0o600)
    for destination in ('/data', '/config'):
        shutil.copytree(mounts[destination]['Source'], snapshot / destination.lstrip('/'))
    old = 'velar-caddy-previous-' + args.change_id.lower()
    guard = 'velar-caddy-rollback-' + args.change_id.lower()
    record = dict(evidence, state='prepared', previous_container=old, previous_container_id=live['Id'])
    write_json(root / 'promotion.json', record)
    # A separate systemd process survives this SSH session and rolls back on timeout.
    arm_guard(args.change_id, guard)
    stopped = False
    renamed = False
    try:
        run(['docker', 'stop', '--time', '10', LIVE])
        stopped = True
        run(['docker', 'rename', LIVE, old])
        renamed = True
        cmd = ['docker', 'run', '-d', '--name', LIVE, '--network', 'host',
               '--restart', 'unless-stopped', '--pids-limit', '128',
               '--label', 'velar.security.change=' + args.change_id,
               '--mount', f'type=bind,src={CONFIG},dst=/etc/caddy/Caddyfile,readonly',
               '--mount', 'type=volume,src=velar_caddy_data,dst=/data',
               '--mount', 'type=volume,src=velar_caddy_config,dst=/config']
        # Preserve explicit overrides in a private file, never command arguments.
        defaults = inspect(live['Image'])['Config'].get('Env', [])
        overrides = [value for value in live['Config'].get('Env', []) if value not in defaults]
        if any('\n' in value or '\r' in value for value in overrides):
            raise RuntimeError('Multiline environment override requires manual review')
        if overrides:
            env_file = root / 'environment-private.env'
            env_file.write_text('\n'.join(overrides) + '\n')
            env_file.chmod(0o600)
            cmd += ['--env-file', str(env_file)]
        log = live['HostConfig']['LogConfig']
        if log.get('Type'):
            cmd += ['--log-driver', log['Type']]
        for key, value in log.get('Config', {}).items():
            cmd += ['--log-opt', key + '=' + value]
        cmd += [evidence['candidate_image_id']] + live['Config']['Cmd']
        record['candidate_container_id'] = run(cmd).strip()
        write_json(root / 'promotion.json', record)
        result = wait_healthy()
        compare_health(evidence['baseline'], result)
        public = fetch(HOSTS[0], path='/?velar_change=' + args.change_id, local=False)
        if public['status'] != 200 or not public['nosniff']:
            raise RuntimeError('Cloudflare public route failed')
        active = inspect(LIVE)
        if active['Image'] != evidence['candidate_image_id']:
            raise RuntimeError('Running image differs from reviewed image')
        record.update(state='healthy', production_health=result, public_health=public,
                      running_image_id=active['Image'])
        write_json(root / 'promotion.json', record)
        # A healthy record makes the guard a no-op even if stopping its timer fails.
        subprocess.run(['systemctl', 'stop', guard + '.timer'], capture_output=True)
        print(json.dumps({'id': args.change_id, 'state': 'healthy',
                          'running_image_id': active['Image'], 'rollback_container': old,
                          'origin_https': 200, 'cloudflare_https': public['status']}))
    except BaseException:
        if renamed:
            rollback(args.change_id)
        elif stopped:
            run(['docker', 'start', LIVE])
            compare_health(evidence['baseline'], wait_healthy())
        raise


def promote(args):
    # Prevent two operators promoting different rehearsals simultaneously.
    # The dead-man rollback deliberately does not depend on this lock, so it can
    # recover a timed-out/hung promoter after its deadline.
    import fcntl
    with (BASE / 'promotion.lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError('Another promotion is active') from None
        promote_locked(args)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='action', required=True)
    staging = sub.add_parser('stage')
    staging.add_argument('--image-id', required=True)
    staging.add_argument('--archive')
    staging.add_argument('--archive-sha256')
    staging.add_argument('--registry-ref')
    staging.add_argument('--baseline-only', action='store_true')
    sub.add_parser('promote').add_argument('--change-id', required=True)
    recovery = sub.add_parser('rollback')
    recovery.add_argument('--change-id', required=True)
    recovery.add_argument('--automatic', action='store_true')
    args = parser.parse_args()
    if os.geteuid() != 0:
        raise RuntimeError('Run as root on the VPS')
    os.umask(0o077)
    private_dir(BASE)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    if args.action == 'stage':
        stage(args)
    elif args.action == 'promote':
        promote(args)
    else:
        rollback(args.change_id, args.automatic)


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        print(type(exc).__name__ + ': ' + str(exc), file=sys.stderr)
        sys.exit(1)

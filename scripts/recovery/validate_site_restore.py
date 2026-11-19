"""Extract selected public services from a recovery archive and rehearse them locally."""

from hashlib import sha256
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import tarfile
from time import sleep
from uuid import uuid4

from validate_workstation_restore import docker


SITE_ROOT = PurePosixPath("srv/velar-v2")
LEADS_ENTRY = PurePosixPath("usr/local/lib/velar-leads/api.py")
NGINX = "docker.io/library/nginx@sha256:901e593c95dc85f5a729f5765516321366ef4ac401821431d408897e95287d0a"
CADDY = "docker.io/library/caddy@sha256:003a97808e781aa9f7e75cc2f43d34d461099031faf5e20faefb9f61126836f0"
PYTHON = "docker.io/library/python@sha256:c5ba3deef00c7758561a0f03c26f44f10589263d40e732b8748e0d1f38f6dd89"
NGINX_CONFIG = Path(__file__).resolve().parents[2] / "infra" / "nginx.conf.example"
CADDY_CONFIG = """{
    admin off
    persist_config off
    skip_install_trust
    auto_https disable_redirects
}
https://velar-recovery.test:8443 {
    tls internal
    handle /api/lead* {
        reverse_proxy 127.0.0.1:8090
    }
    handle {
        reverse_proxy website:8080
    }
}
"""


class ArchiveBytes:
    def __init__(self, stream):
        self.stream = stream
        self.digest = sha256()
        self.size = 0

    def read(self, size):
        data = self.stream.read(size)
        self.size += len(data)
        if self.size > 1024**3:
            raise RuntimeError("Backup archive exceeds the rehearsal limit.")
        self.digest.update(data)
        return data


def extract_public_components(stream, work, expected_hash):
    """Copy regular files from the allowlist, never materialize the full archive."""
    source = ArchiveBytes(stream)
    site = work / "website"
    lead = work / "api.py"
    files = 0
    with tarfile.open(fileobj=source, mode="r|gz") as archive:
        for member in archive:
            path = PurePosixPath(member.name)
            if SITE_ROOT in path.parents:
                parts = path.relative_to(SITE_ROOT).parts
                if any(not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]*", part) or
                       Path(part).is_reserved() or part.endswith(".") for part in parts):
                    raise RuntimeError("Unexpected path in the website archive.")
                target = site.joinpath(*parts)
            elif path == LEADS_ENTRY:
                target = lead
            else:
                continue
            if member.isdir() and target != lead:
                continue
            if not member.isfile() or member.size > 32 * 1024**2 or files >= 1000:
                raise RuntimeError("Unexpected file type or size in the selected archive entries.")
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.extractfile(member) as content, target.open("xb") as output:
                shutil.copyfileobj(content, output)
            files += 1
    while source.read(1024 * 1024):
        pass
    if source.digest.hexdigest() != expected_hash:
        raise RuntimeError("SHA-256 verification failed for files.tar.gz.")
    if not lead.is_file() or not all((site / path).is_file() for path in ("index.html", "app.js")):
        raise RuntimeError("The archive lacks required website or lead service files.")
    return files


def require_site_images():
    docker("image", "inspect", NGINX, CADDY, PYTHON)


def mount(source, destination):
    return f"type=bind,source={source},target={destination},readonly"


def validate_site(work, sqlite_path):
    suffix = uuid4().hex[:12]
    network, nginx, caddy, leads = (f"velar-site-drill-{kind}-{suffix}" for kind in ("net", "nginx", "caddy", "leads"))
    config = work / "Caddyfile"
    config.write_text(CADDY_CONFIG, encoding="ascii")
    ca = work / "trust"
    ca.mkdir()
    seed = work / "leads-seed.sqlite3"
    shutil.copyfile(sqlite_path, seed)
    if os.name == "posix":
        # Restic preserves the root-owned 0600 source. Only the lead UID reads this disposable copy.
        seed.chmod(0o400)
        os.chown(seed, 101, 101)
    hardening = ("--pull", "never", "--read-only", "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
                 "--memory", "128m", "--pids-limit", "80", "--user", "101:101")
    docker("network", "create", "--internal", network)
    try:
        docker("run", "-d", "--name", nginx, *hardening, "--network", network, "--network-alias", "website",
               "--tmpfs", "/tmp:rw,noexec,nosuid,nodev,size=16m,mode=1777",
               "--mount", mount(NGINX_CONFIG, "/etc/nginx/nginx.conf"),
               "--mount", mount(work / "website", "/usr/share/nginx/html"),
               "--entrypoint", "nginx", NGINX, "-g", "daemon off;")
        docker("run", "-d", "--name", caddy, *hardening, "--network", network, "--network-alias", "velar-recovery.test",
               "--tmpfs", "/data:rw,noexec,nosuid,nodev,size=16m,uid=101,gid=101",
               "--tmpfs", "/config:rw,noexec,nosuid,nodev,size=8m,uid=101,gid=101",
               "--mount", mount(config, "/etc/caddy/Caddyfile"),
               CADDY, "caddy", "run", "--config", "/etc/caddy/Caddyfile", "--adapter", "caddyfile")
        # The lead service is designed to listen on loopback. Share only the proxy's isolated namespace.
        docker("run", "-d", "--name", leads, *hardening, "--network", f"container:{caddy}",
               "--mount", mount(work / "api.py", "/app/api.py"), "--mount", mount(ca, "/trust"),
               "--mount", mount(seed, "/seed/leads.sqlite3"), "-e", "VELAR_LEADS_DB=/lead-db/leads.sqlite3",
               "--tmpfs", "/lead-db:rw,noexec,nosuid,nodev,size=32m,uid=101,gid=101,mode=0700",
               PYTHON, "python", "-B", "-c",
               "import runpy, shutil; shutil.copyfile('/seed/leads.sqlite3', '/lead-db/leads.sqlite3'); "
               "runpy.run_path('/app/api.py', run_name='__main__')")
        for _ in range(30):
            cert = docker("exec", caddy, "cat", "/data/caddy/pki/authorities/local/root.crt", check=False)
            if cert.returncode == 0 and cert.stdout.startswith(b"-----BEGIN CERTIFICATE-----"):
                (ca / "root.crt").write_bytes(cert.stdout)
                break
            sleep(1)
        else:
            raise RuntimeError("The proxy did not generate its test CA certificate.")
        for _ in range(30):
            probe = docker("exec", "-i", leads, "python", "-B", "-", input=b"""
import hashlib, ssl, urllib.request
tls = ssl.create_default_context(cafile='/trust/root.crt')
base = 'https://velar-recovery.test:8443'
with urllib.request.urlopen(base + '/api/lead/health', context=tls, timeout=3) as response:
    assert response.status == 200
with urllib.request.urlopen(base + '/', context=tls, timeout=3) as response:
    assert response.status == 200
    print(hashlib.sha256(response.read()).hexdigest())
""", check=False)
            if probe.returncode == 0:
                break
            if docker("inspect", "-f", "{{.State.Running}}", leads).stdout.strip() == b"false":
                raise RuntimeError("The isolated lead service exited before the HTTPS health check.")
            sleep(1)
        else:
            raise RuntimeError("Website or lead health did not respond over verified laboratory TLS.")
        if probe.stdout.strip().decode() != sha256((work / "website" / "index.html").read_bytes()).hexdigest():
            raise RuntimeError("The HTTPS site did not serve the restored index.")
        submitted = docker("exec", "-i", leads, "python", "-B", "-", input=b"""
import json, sqlite3, ssl, urllib.request, uuid
from contextlib import closing
email = 'recovery-' + uuid.uuid4().hex + '@example.test'
body = {'name': 'VELAR Recovery Test', 'company': 'Synthetic Fixture', 'email': email,
        'service': 'appsec', 'context': 'Synthetic request for the VELAR recovery rehearsal.',
        'consent': True, 'website': ''}
request = urllib.request.Request('https://velar-recovery.test:8443/api/lead',
                                 data=json.dumps(body).encode(), headers={'Content-Type':'application/json'})
with urllib.request.urlopen(request, context=ssl.create_default_context(cafile='/trust/root.crt'), timeout=5) as response:
    assert 200 <= response.status < 300
with closing(sqlite3.connect('file:/lead-db/leads.sqlite3?mode=ro', uri=True)) as db:
    assert db.execute('SELECT COUNT(*) FROM leads WHERE email = ?', (email,)).fetchone() == (1,)
""", check=False)
        if submitted.returncode:
            raise RuntimeError("The synthetic lead was not accepted and persisted in the temporary database.")
        for name in (nginx, caddy, leads):
            if docker("inspect", "-f", "{{len .HostConfig.PortBindings}}", name).stdout.strip() != b"0":
                raise RuntimeError("Unexpected published host port in the site rehearsal.")
        print("SITE_RESTORE_OK site_sha256=ok leads_health_http=200 synthetic_lead_saved=ok tls_chain=ok internal_dns=ok host_ports=0", flush=True)
    finally:
        for name in (leads, caddy, nginx):
            docker("rm", "-f", name, check=False)
        docker("network", "rm", network, check=False)

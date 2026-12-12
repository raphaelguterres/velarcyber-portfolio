"""Isolated workstation restore rehearsal. Never connects to production databases."""
import gzip
import argparse
from contextlib import closing
import os
from pathlib import Path
import platform
import re
import secrets
import socket
import sqlite3
import subprocess
import sys
import time

DB = "velar-workstation-restore-db"
PORTAL = "velar-workstation-restore-portal"
NETWORK = "velar-workstation-restore-net"
# The release image built for the portal. The Azure drill pulls the same release
# from a private registry by digest and passes it in VELAR_PORTAL_IMAGE.
PORTAL_IMAGE = os.environ.get("VELAR_PORTAL_IMAGE", "velar-portal:release-56238b6")
PORTAL_IMAGE_PATTERN = r"velar-portal:release-[0-9a-f]{7}|ghcr\.io/[a-z0-9-]+/[a-z0-9._-]+@sha256:[0-9a-f]{64}"
AZURE_LAB_MARKER = "velar-recovery-azure"


def call(*args, input=None, check=True):
    result = subprocess.run(args, input=input, capture_output=True, check=False)
    if check and result.returncode:
        raise RuntimeError(f"Command failed ({args[0]} {args[1] if len(args)>1 else ''}), code {result.returncode}")
    return result


def docker(*args, **kwargs):
    return call("docker", *args, **kwargs)


def cleanup(*env_files):
    for name in (PORTAL, DB):
        docker("rm", "-f", name, check=False)
    docker("network", "rm", NETWORK, check=False)
    for env in env_files:
        env.unlink(missing_ok=True)


def check_docker_prerequisites():
    if platform.system() == "Windows":
        if docker("context", "show").stdout.strip() != b"desktop-linux":
            raise RuntimeError("Select the Docker Desktop Linux context before running the rehearsal.")
    elif platform.system() == "Linux":
        marker = Path("/etc/velar-recovery-lab")
        label = marker.read_text().strip() if marker.is_file() else ""
        if os.environ.get("DOCKER_HOST") or os.environ.get("DOCKER_CONTEXT"):
            raise RuntimeError("Remove Docker endpoint overrides for the recovery rehearsal.")
        endpoint = docker("context", "inspect", "--format", "{{.Endpoints.docker.Host}}").stdout.strip()
        root = docker("info", "--format", "{{.DockerRootDir}}").stdout.strip()
        if label == AZURE_LAB_MARKER:
            # Disposable Azure drill VM created by infra/recovery-drill/criar-vm-ensaio.ps1.
            vendor = Path("/sys/class/dmi/id/sys_vendor")
            if (not vendor.is_file() or vendor.read_text().strip() != "Microsoft Corporation" or
                    not socket.gethostname().startswith("vm-velar-recovery")):
                raise RuntimeError("The Azure marker is only valid on the disposable recovery drill VM.")
            if endpoint != b"unix:///var/run/docker.sock" or root != b"/var/lib/docker":
                raise RuntimeError("The drill VM must use its own local Docker engine.")
        else:
            if "microsoft" not in platform.release().lower() or label != "velar-recovery-lab":
                raise RuntimeError("Run the Linux rehearsal inside the dedicated recovery WSL distribution.")
            if endpoint != b"unix:///var/run/docker.sock" or root != b"/var/lib/velar-recovery-docker":
                raise RuntimeError("The dedicated local recovery Docker engine is required.")
    else:
        raise RuntimeError("Run the rehearsal in the dedicated WSL lab or authorized Windows PC.")
    if not re.fullmatch(PORTAL_IMAGE_PATTERN, PORTAL_IMAGE):
        raise RuntimeError("VELAR_PORTAL_IMAGE must be the local release tag or a ghcr.io image pinned by digest.")
    images = docker("image", "inspect", "postgres:17", PORTAL_IMAGE, check=False)
    if images.returncode:
        raise RuntimeError("Start the lab Docker engine and verify both rehearsal images are available locally.")


def main():
    parser = argparse.ArgumentParser(description="Isolated Docker rehearsal from a staged VELAR backup")
    parser.add_argument("--backup-dir", type=Path, required=True)
    opts = parser.parse_args()
    here = opts.backup_dir.resolve(strict=True)
    env = here / "portal.synthetic.env"
    db_env = here / "postgres.synthetic.env"
    check_docker_prerequisites()
    for name in (DB, PORTAL):
        if docker("container", "inspect", name, check=False).returncode == 0:
            raise RuntimeError(f"Existing container {name}; refusing to replace it")
    if docker("network", "inspect", NETWORK, check=False).returncode == 0:
        raise RuntimeError("Existing drill network; refusing to replace it")

    dump = here / "postgres-all.sql.gz"
    sqlite = here / "leads.sqlite3"
    if not dump.is_file() or not sqlite.is_file():
        raise RuntimeError("Missing staged backup components")
    with closing(sqlite3.connect(f"{sqlite.as_uri()}?mode=ro", uri=True)) as connection:
        integrity = connection.execute("PRAGMA integrity_check").fetchone()[0]
        if integrity != "ok":
            raise RuntimeError("SQLite integrity check failed")
        count = connection.execute("SELECT count(*) FROM sqlite_master WHERE type='table'").fetchone()[0]

    docker("network", "create", "--driver", "bridge", "--internal", NETWORK)
    try:
        db_env.write_text(f"POSTGRES_PASSWORD={secrets.token_hex(32)}\n", encoding="ascii")
        docker("run", "-d", "--pull", "never", "--name", DB,
               "--network", NETWORK, "--network-alias", "db",
               "--memory", "512m", "--pids-limit", "128",
               "--tmpfs", "/var/lib/postgresql/data:rw,size=256m",
               "--tmpfs", "/var/run/postgresql:rw,size=16m",
               "--env-file", str(db_env), "-e", "POSTGRES_HOST_AUTH_METHOD=scram-sha-256",
               "-e", "POSTGRES_INITDB_ARGS=--auth-host=scram-sha-256 --auth-local=trust",
               "-e", "POSTGRES_USER=velar_restore_bootstrap",
               "-e", "POSTGRES_DB=restore_control",
               "postgres:17")
        for _ in range(60):
            definitive = docker("exec", DB, "cat", "/proc/1/comm", check=False).stdout.strip() == b"postgres"
            ready = docker("exec", DB, "pg_isready", "-U", "velar_restore_bootstrap", "-d", "restore_control", check=False).returncode == 0
            if definitive and ready:
                break
            time.sleep(1)
        else:
            raise RuntimeError("Temporary PostgreSQL failed to start")

        # Stream gzip directly to psql; no uncompressed SQL file on the PC.
        proc = subprocess.Popen(["docker", "exec", "-i", DB, "psql", "-X", "-q",
                                 "-v", "ON_ERROR_STOP=1", "-U", "velar_restore_bootstrap", "-d", "restore_control"],
                                stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        with gzip.open(dump, "rb") as stream:
            while chunk := stream.read(64 * 1024):
                proc.stdin.write(chunk)
        proc.stdin.close()
        proc.stderr.read()
        if proc.wait() != 0:
            raise RuntimeError("SQL import failed (details withheld)")

        counts = docker("exec", DB, "psql", "-X", "-qAt", "-U", "velar_restore_bootstrap", "-d", "velar",
                        "-c", "SELECT count(*) FROM information_schema.tables WHERE table_schema IN ('portal','portal_auth') AND table_type='BASE TABLE';").stdout.strip()
        if not counts.isdigit() or int(counts) < 10:
            raise RuntimeError("Restored application tables below expected minimum")
        role = docker("exec", DB, "psql", "-X", "-qAt", "-U", "velar_restore_bootstrap", "-d", "velar", "-c",
                      "SELECT rolcanlogin AND NOT (rolsuper OR rolcreatedb OR rolcreaterole OR rolbypassrls) "
                      "FROM pg_roles WHERE rolname = 'velar_auth';").stdout.strip()
        if role != b"t":
            raise RuntimeError("The restored portal database role is missing or has unexpected privileges.")
        password = secrets.token_hex(32)
        docker("exec", "-i", DB, "psql", "-X", "-q", "-v", "ON_ERROR_STOP=1",
               "-U", "velar_restore_bootstrap", "-d", "velar",
               input=f"ALTER ROLE velar_auth PASSWORD '{password}';\n".encode("ascii"))
        auth_probe = 'IFS= read -r PGPASSWORD; export PGPASSWORD; exec psql -XqAt -h 127.0.0.1 -U velar_auth -d velar -c "SELECT current_user"'
        accepted = docker("exec", "-i", DB, "sh", "-c", auth_probe, input=f"{password}\n".encode("ascii"))
        rejected = docker("exec", "-i", DB, "sh", "-c", auth_probe,
                          input=b"discarded-incorrect-password\n", check=False)
        if (accepted.stdout.strip() != b"velar_auth" or not rejected.returncode or
                b"password authentication failed" not in rejected.stderr):
            raise RuntimeError("Password authentication for the restored portal role did not behave as expected.")
        env.write_text("BETTER_AUTH_URL=http://localhost:3000\n"
                       f"BETTER_AUTH_SECRET={secrets.token_hex(32)}\n"
                       f"VELAR_AUTH_DATABASE_URL=postgres://velar_auth:{password}@db:5432/velar\n", encoding="ascii")
        docker("run", "-d", "--pull", "never", "--name", PORTAL,
               "--network", NETWORK, "--read-only", "--tmpfs", "/tmp:rw,noexec,nosuid,size=64m",
               "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
               "--memory", "512m", "--pids-limit", "128", "--env-file", str(env),
               PORTAL_IMAGE)
        for _ in range(45):
            probe = docker("exec", PORTAL, "node", "-e",
                           "fetch('http://127.0.0.1:3000/').then(r=>{if(r.status!==200)process.exit(1)}).catch(()=>process.exit(1))",
                           check=False)
            if probe.returncode == 0:
                break
            time.sleep(1)
        else:
            raise RuntimeError("Restored portal failed its private HTTP check")
        redirect = docker("exec", PORTAL, "node", "-e",
                          "fetch('http://127.0.0.1:3000/portal',{redirect:'manual'}).then(r=>{if(![302,303,307].includes(r.status))process.exit(1)}).catch(()=>process.exit(1))",
                          check=False)
        if redirect.returncode:
            raise RuntimeError("Unauthenticated portal redirect failed")
        for name in (DB, PORTAL):
            ports = docker("inspect", "-f", "{{len .HostConfig.PortBindings}}", name).stdout.strip()
            if ports != b"0":
                raise RuntimeError("Unexpected published host port")
        print(f"OFFHOST_RESTORE_OK tables={counts.decode()} sqlite_tables={count} sqlite_integrity={integrity} "
              "portal_db_role=velar_auth db_password=ok wrong_password=rejected portal_http=200 guest_redirect=ok host_ports=0")
    finally:
        cleanup(env, db_env)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("OFFHOST_RESTORE_FAILED:", str(exc), file=sys.stderr)
        sys.exit(1)

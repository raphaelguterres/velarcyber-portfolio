#!/usr/bin/env python3
"""Restore an existing VELAR snapshot in disposable, networkless resources.

Run as root on the backup host. Prints aggregate evidence only. Never queries
live databases, publishes ports, uploads data, or changes backup timers.
"""

import argparse
import datetime as dt
import gzip
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import sqlite3
import subprocess
import tempfile
import time


def run(*args, data=None, timeout=60):
    result = subprocess.run(args, input=data, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, timeout=timeout)
    if result.returncode:
        # Tool output may contain restored data or role names. Keep it private.
        operation = "postgres restore/query" if "psql" in args else " ".join(args[:2])
        raise RuntimeError(f"{operation} failed (exit {result.returncode}); no raw output emitted")
    return result.stdout.decode("utf-8", errors="strict").strip()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", required=True,
                        help="Existing directory directly below /var/backups/velar")
    parser.add_argument("--image", required=True,
                        help="Existing local PostgreSQL image SHA256 ID (no pull)")
    opts = parser.parse_args()
    if os.geteuid() != 0:
        raise SystemExit("Run as root; backup files remain on the VPS")
    os.umask(0o077)
    base = Path("/var/backups/velar").resolve(strict=True)
    snapshot = Path(opts.snapshot).resolve(strict=True)
    if snapshot.parent != base or not re.fullmatch(r"\d{8}T\d{6}Z", snapshot.name):
        raise SystemExit("Snapshot must be a dated direct child of /var/backups/velar")
    if not re.fullmatch(r"sha256:[a-f0-9]{64}", opts.image):
        raise SystemExit("Use a local image ID, not a mutable tag")
    for name in ("postgres-all.sql.gz", "leads.sqlite3", "SHA256SUMS"):
        target = snapshot / name
        if target.is_symlink() or not target.is_file():
            raise SystemExit("Expected regular backup files; symlinks are refused")
    # Reject checksum paths outside the snapshot before invoking sha256sum.
    manifest = (snapshot / "SHA256SUMS").read_text()
    for line in manifest.splitlines():
        if not re.fullmatch(r"[a-fA-F0-9]{64} [ *][A-Za-z0-9_.-]+", line):
            raise SystemExit("Unexpected checksum manifest format")
    checked = subprocess.run(["sha256sum", "-c", "SHA256SUMS"], cwd=snapshot,
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if checked.returncode:
        raise SystemExit("Snapshot checksum verification failed")
    started = time.monotonic()
    checked_at = dt.datetime.now(dt.timezone.utc)
    created_at = dt.datetime.strptime(snapshot.name, "%Y%m%dT%H%M%SZ").replace(tzinfo=dt.timezone.utc)
    evidence = {
        "checked_at_utc": checked_at.isoformat(),
        "source": "local_snapshot_not_offsite",
        "snapshot": snapshot.name,
        "snapshot_age_seconds": round((checked_at - created_at).total_seconds(), 3),
        "snapshot_checksum": "pass",
        "postgres_image_id": opts.image,
    }
    work = Path(tempfile.mkdtemp(prefix="velar-restore-", dir="/var/tmp")).resolve()
    container = "velar-restore-" + secrets.token_hex(6)
    launched = False
    try:
        # Copy SQLite into the disposable workspace before opening it.
        sqlite_copy = work / "leads.sqlite3"
        shutil.copyfile(snapshot / "leads.sqlite3", sqlite_copy)
        with sqlite3.connect(f"file:{sqlite_copy}?mode=ro&immutable=1", uri=True) as db:
            if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise RuntimeError("SQLite integrity check failed")
            tables = db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'").fetchall()
            records = sum(db.execute('SELECT count(*) FROM "' + name.replace('"', '""') + '"').fetchone()[0]
                          for (name,) in tables)
        evidence["sqlite"] = {"integrity": "pass", "table_count": len(tables), "aggregate_rows": records}
        # Use the image already deployed. Docker is forbidden from pulling it.
        env = work / "restore.env"
        env.write_text("POSTGRES_USER=velar_restore_bootstrap\n"
                       "POSTGRES_DB=restore_control\n"
                       f"POSTGRES_PASSWORD={secrets.token_urlsafe(32)}\n")
        os.chmod(env, 0o600)
        run("docker", "image", "inspect", opts.image, "--format", "{{.Id}}")
        # The postgres:17 Debian image uses uid/gid 999. Fail closed if changed.
        actual_uid = run("docker", "run", "--rm", "--pull=never", "--network=none",
                         "--read-only", "--cap-drop=ALL", "--security-opt=no-new-privileges",
                         "--entrypoint=id", opts.image, "-u", "postgres")
        if actual_uid != "999":
            raise RuntimeError("Review the image postgres UID before setting tmpfs ownership")
        run("docker", "run", "-d", "--pull=never", "--name", container,
            "--network=none", "--read-only", "--cap-drop=ALL",
            "--security-opt=no-new-privileges", "--user=999:999",
            "--memory=256m", "--cpus=0.5", "--pids-limit=96",
            "--tmpfs=/var/lib/postgresql/data:rw,noexec,nosuid,size=128m,uid=999,gid=999,mode=0700",
            "--tmpfs=/var/run/postgresql:rw,noexec,nosuid,size=4m,uid=999,gid=999,mode=0770",
            "--tmpfs=/tmp:rw,noexec,nosuid,size=16m,uid=999,gid=999,mode=1777",
            "--env-file", str(env), opts.image)
        launched = True
        for _ in range(60):
            # initdb briefly starts a temporary server. Wait for the final
            # postgres process to replace the entrypoint shell before probing.
            main_process = subprocess.run(["docker", "exec", container, "cat", "/proc/1/comm"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
            ready = subprocess.run(["docker", "exec", container, "pg_isready", "-U", "velar_restore_bootstrap", "-d", "restore_control"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if main_process.stdout.strip() == b"postgres" and ready.returncode == 0:
                break
            time.sleep(1)
        else:
            raise RuntimeError("Restore container did not become ready in 60 seconds")
        info = json.loads(run("docker", "inspect", container))[0]
        if info["HostConfig"]["NetworkMode"] != "none" or info["HostConfig"]["PortBindings"]:
            raise RuntimeError("Restore isolation check failed")
        with gzip.open(snapshot / "postgres-all.sql.gz", "rb") as source:
            dump = source.read()
        # Restore the actual logical dump, with every SQL error fatal.
        run("docker", "exec", "-i", container, "psql", "-X", "-U", "velar_restore_bootstrap",
            "-d", "restore_control", "-v", "ON_ERROR_STOP=1", data=dump)
        expected_tables = len(re.findall(rb"^CREATE TABLE ", dump, re.MULTILINE))
        copy_blocks = re.findall(rb"^COPY [^\n]+ FROM stdin;\n(.*?)^\\\.$", dump,
                                 re.MULTILINE | re.DOTALL)
        expected_rows = sum(len(block.splitlines()) for block in copy_blocks)
        if len(copy_blocks) != expected_tables:
            raise RuntimeError("Review dump format: expected one COPY block per restored table")
        del dump
        databases = run("docker", "exec", container, "psql", "-XAt", "-U", "velar_restore_bootstrap",
                        "-d", "restore_control", "-c",
                        "SELECT datname FROM pg_database WHERE NOT datistemplate AND datname <> 'restore_control' ORDER BY datname").splitlines()
        table_count = row_count = 0
        for database in databases:
            summary = run("docker", "exec", container, "psql", "-XAt", "-U", "velar_restore_bootstrap",
                          "-d", database, "-c",
                          "SELECT count(*) FROM information_schema.tables WHERE table_schema NOT IN ('pg_catalog','information_schema') AND table_type='BASE TABLE'")
            table_count += int(summary)
            counts = run("docker", "exec", "-i", container, "psql", "-XAt", "-U", "velar_restore_bootstrap",
                         "-d", database, "-v", "ON_ERROR_STOP=1",
                         data=b"SELECT format('SELECT count(*) FROM %I.%I', schemaname, tablename) FROM pg_tables WHERE schemaname NOT IN ('pg_catalog','information_schema')\n\\gexec\n")
            row_count += sum(int(value) for value in counts.splitlines() if value)
        if table_count != expected_tables:
            raise RuntimeError(f"Restored table count {table_count} differs from dump CREATE TABLE count {expected_tables}")
        if row_count != expected_rows:
            raise RuntimeError(f"Restored aggregate rows {row_count} differ from dump COPY rows {expected_rows}")
        evidence["postgres"] = {"restore": "pass", "table_count": table_count,
                                "expected_tables_in_dump": expected_tables, "aggregate_rows": row_count,
                                "expected_aggregate_rows_in_dump": expected_rows,
                                "network": "none", "published_ports": 0, "readonly_rootfs": True}
        evidence["restore_elapsed_seconds"] = round(time.monotonic() - started, 3)
        evidence["limitations"] = ["No offsite copy tested", "No application login tested",
                                   "Role password hashes intentionally absent from dump",
                                   "Snapshot age is observed exposure, not an RPO guarantee",
                                   "Restore duration excludes whole-VPS recovery"]
    finally:
        if launched:
            run("docker", "rm", "-f", container)
        if work.parent == Path("/var/tmp") and work.name.startswith("velar-restore-"):
            shutil.rmtree(work)
        else:
            raise RuntimeError("Refused cleanup outside isolated workspace")
    evidence["temporary_resources_removed"] = True
    print(json.dumps(evidence, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, subprocess.TimeoutExpired) as error:
        raise SystemExit(f"Restore validation failed: {error}") from None

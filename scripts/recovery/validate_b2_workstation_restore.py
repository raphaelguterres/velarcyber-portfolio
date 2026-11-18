"""Restore only the database files needed by the Windows recovery rehearsal."""

import argparse
from getpass import getpass
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic

from validate_workstation_restore import check_docker_prerequisites


PAYLOADS = ("postgres-all.sql.gz", "leads.sqlite3")
MANIFEST = "SHA256SUMS"
VALIDATOR = Path(__file__).with_name("validate_workstation_restore.py")
B2_REPOSITORY = r"s3:https://s3\.[a-z0-9-]+\.backblazeb2\.com/[a-zA-Z0-9-]+/velar-production"


def restore_databases(restic, repository, snapshot, snapshot_dir, target, env):
    command = [
        restic, "--repo", repository, "--no-lock", "--no-cache", "restore",
        f"{snapshot}:{snapshot_dir}", "--target", str(target),
    ]
    for name in (*PAYLOADS, MANIFEST):
        command.extend(("--include", f"/{name}"))
    result = subprocess.run(command, env=env, stdin=subprocess.DEVNULL, capture_output=True)
    if result.returncode:
        raise RuntimeError(f"Restic restore failed (exit {result.returncode}). Check the key, password and snapshot path.")

    entries = {path.name: path for path in target.iterdir()}
    if set(entries) != {*PAYLOADS, MANIFEST} or any(
        path.is_symlink() or not path.is_file() for path in entries.values()
    ):
        raise RuntimeError("Restored files did not match the three expected files.")

    manifest = entries[MANIFEST].read_text(encoding="ascii").splitlines()
    for name in PAYLOADS:
        expected = [
            match[1] for line in manifest
            if (match := re.fullmatch(r"([a-fA-F0-9]{64}) [ *]" + re.escape(name), line))
        ]
        with entries[name].open("rb") as payload:
            actual = hashlib.file_digest(payload, "sha256").hexdigest()
        if len(expected) != 1 or expected[0].lower() != actual:
            raise RuntimeError(f"SHA-256 verification failed for {name}.")


def main():
    parser = argparse.ArgumentParser(description="Rehearse recovery directly from Backblaze B2 on Windows")
    parser.add_argument("--repository", required=True)
    parser.add_argument("--snapshot", required=True)
    parser.add_argument("--backup-stamp", required=True)
    parser.add_argument("--restic", default="restic")
    args = parser.parse_args()

    if sys.platform != "win32" or not sys.stdin.isatty() or not sys.stderr.isatty():
        parser.error("Run this command in an interactive terminal on the authorized Windows PC.")
    if not re.fullmatch(B2_REPOSITORY, args.repository):
        parser.error("Use the HTTPS Backblaze B2 S3 endpoint and the velar-production prefix.")
    if not re.fullmatch(r"[0-9a-f]{8}|[0-9a-f]{64}", args.snapshot):
        parser.error("Provide a Restic snapshot ID of 8 or 64 lowercase hex digits.")
    if not re.fullmatch(r"\d{8}T\d{6}Z", args.backup_stamp):
        parser.error("Provide the UTC backup folder stamp, such as 20261118T062216Z.")
    restic = shutil.which(args.restic)
    if restic is None:
        parser.error("Restic is missing. Install it or pass the executable path with --restic.")
    check_docker_prerequisites()

    # Supply credentials only to the Restic subprocess. The Docker validator uses the original environment.
    env = {
        key: value for key, value in os.environ.items()
        if not key.upper().startswith(("RESTIC_", "AWS_", "B2_"))
    }
    for key, prompt in (
        ("AWS_ACCESS_KEY_ID", "B2 recovery key ID: "),
        ("AWS_SECRET_ACCESS_KEY", "B2 recovery application key: "),
        ("RESTIC_PASSWORD", "Restic repository password: "),
    ):
        env[key] = getpass(prompt)
        if not env[key]:
            raise RuntimeError("A required recovery credential was empty.")

    started = monotonic()
    with TemporaryDirectory(prefix="velar-b2-recovery-") as scratch:
        target = Path(scratch)
        restore_databases(restic, args.repository, args.snapshot,
                          f"/var/backups/velar/{args.backup_stamp}", target, env)
        del env
        print(f"B2_DATABASE_RESTORE_OK snapshot={args.snapshot} sha256=ok elapsed_s={monotonic() - started:.2f}", flush=True)
        subprocess.run([sys.executable, str(VALIDATOR), "--backup-dir", str(target)], check=True)


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, subprocess.CalledProcessError, EOFError) as exc:
        sys.exit(f"B2_WORKSTATION_DRILL_FAILED: {exc}")

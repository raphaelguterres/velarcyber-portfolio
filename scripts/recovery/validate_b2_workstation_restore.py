"""Restore only the database files needed by the Windows recovery rehearsal."""

import argparse
from base64 import b64encode
from getpass import getpass
import hashlib
from http.client import HTTPException, HTTPSConnection
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory
from threading import Timer
from time import monotonic

from validate_site_restore import extract_public_components, require_site_images, validate_site
from validate_workstation_restore import check_docker_prerequisites


PAYLOADS = ("postgres-all.sql.gz", "leads.sqlite3")
MANIFEST = "SHA256SUMS"
VALIDATOR = Path(__file__).with_name("validate_workstation_restore.py")
B2_REPOSITORY = r"s3:(https://s3\.([a-z0-9-]+)\.backblazeb2\.com)/([a-zA-Z0-9-]+)/velar-production"
RESTORE_TIMEOUT_SECONDS = 300


def prompt_credential(prompt):
    while True:
        value = getpass(prompt)
        if value.strip():
            return value
        print("This field is required. Enter its value or press Ctrl+C to cancel.", file=sys.stderr)


def verify_b2_key(key_id, application_key, endpoint, bucket):
    auth = b64encode(f"{key_id}:{application_key}".encode()).decode("ascii")
    connection = HTTPSConnection("api.backblazeb2.com", timeout=10)
    try:
        connection.request("GET", "/b2api/v4/b2_authorize_account",
                           headers={"Authorization": f"Basic {auth}"})
        response = connection.getresponse()
        if response.status == 401:
            raise RuntimeError("B2 rejected the Key ID and Application Key pair (HTTP 401).")
        if response.status != 200:
            raise RuntimeError(f"B2 key verification returned HTTP {response.status}.")
        storage = json.loads(response.read(65536))["apiInfo"]["storageApi"]
        allowed = storage["allowed"]
        capabilities = set(allowed["capabilities"])
        buckets = allowed["buckets"]
        prefix = allowed["namePrefix"] or ""
        if storage["s3ApiUrl"] != endpoint:
            raise RuntimeError("The B2 key belongs to a different region than the repository endpoint.")
        if buckets and bucket not in {item["name"] for item in buckets}:
            raise RuntimeError("The B2 key does not include the VELAR backup bucket.")
        if not {"listFiles", "readFiles"} <= capabilities or not "velar-production/".startswith(prefix):
            raise RuntimeError("The B2 key cannot list and read the velar-production/ backup prefix.")
    except (OSError, HTTPException):
        raise RuntimeError("The Windows PC could not complete the short B2 key verification request.") from None
    except (ValueError, KeyError, TypeError):
        raise RuntimeError("B2 returned an unexpected key verification response.") from None
    finally:
        connection.close()


def restic_error_hint(stderr):
    error = (stderr or b"").lower()
    if b"wrong password or no key found" in error:
        return "Restic could not unlock the repository. Check the repository password."
    if any(code in error for code in (b"invalidaccesskeyid", b"signaturedoesnotmatch", b"invalid access key")):
        return "B2 rejected authentication. Check that both B2 key fields are from the same application key."
    if any(code in error for code in (b"accessdenied", b"access denied", b"403 forbidden")):
        return "B2 denied access. Check the read-only key permissions, bucket and prefix."
    if b"snapshot" in error and b"not found" in error:
        return "Restic could not find the requested snapshot or its folder."
    if any(code in error for code in (b"no such host", b"i/o timeout", b"certificate signed by unknown authority")):
        return "Restic reported a connection problem. Check DNS, HTTPS and any proxy on this PC."
    return "Check the B2 key, Restic password and snapshot path."


def run_restic(restic, repository, arguments, env, timeout, stage):
    command = [restic, "--repo", repository, "--no-lock", "--no-cache", *arguments]
    try:
        result = subprocess.run(command, env=env, stdin=subprocess.DEVNULL, capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"Restic {stage} timed out after {timeout} seconds. {restic_error_hint(exc.stderr)}") from None
    if result.returncode:
        raise RuntimeError(f"Restic {stage} failed (exit {result.returncode}). {restic_error_hint(result.stderr)}")


def manifest_hash(manifest, name):
    expected = [
        match[1] for line in manifest
        if (match := re.fullmatch(r"([a-fA-F0-9]{64}) [ *]" + re.escape(name), line))
    ]
    if len(expected) != 1:
        raise RuntimeError(f"Expected exactly one SHA-256 entry for {name}.")
    return expected[0].lower()


def restore_databases(restic, repository, snapshot, snapshot_dir, target, env):
    arguments = ["restore", f"{snapshot}:{snapshot_dir}", "--target", str(target)]
    for name in (*PAYLOADS, MANIFEST):
        arguments.extend(("--include", f"/{name}"))
    run_restic(restic, repository, arguments, env, RESTORE_TIMEOUT_SECONDS, "restore")

    entries = {path.name: path for path in target.iterdir()}
    if set(entries) != {*PAYLOADS, MANIFEST} or any(
        path.is_symlink() or not path.is_file() for path in entries.values()
    ):
        raise RuntimeError("Restored files did not match the three expected files.")

    manifest = entries[MANIFEST].read_text(encoding="ascii").splitlines()
    for name in PAYLOADS:
        with entries[name].open("rb") as payload:
            actual = hashlib.file_digest(payload, "sha256").hexdigest()
        if manifest_hash(manifest, name) != actual:
            raise RuntimeError(f"SHA-256 verification failed for {name}.")


def restore_public_components(restic, repository, snapshot, snapshot_dir, target, work, env):
    expected = manifest_hash((target / MANIFEST).read_text(encoding="ascii").splitlines(), "files.tar.gz")
    command = [restic, "--repo", repository, "--no-lock", "--no-cache", "dump", snapshot,
               f"{snapshot_dir}/files.tar.gz"]
    with subprocess.Popen(command, env=env, stdin=subprocess.DEVNULL,
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as process:
        timer = Timer(RESTORE_TIMEOUT_SECONDS, process.kill)
        timer.start()
        try:
            files = extract_public_components(process.stdout, work, expected)
            if process.wait() != 0:
                raise RuntimeError("Restic could not complete the service archive stream.")
        except tarfile.TarError:
            raise RuntimeError("The service archive stream was incomplete or invalid.") from None
        finally:
            timer.cancel()
            if process.poll() is None:
                process.kill()
    print(f"B2_PUBLIC_COMPONENTS_RESTORE_OK files={files} archive_sha256=ok", flush=True)


def main():
    parser = argparse.ArgumentParser(description="Rehearse recovery directly from Backblaze B2 on Windows")
    parser.add_argument("--repository", required=True)
    parser.add_argument("--snapshot", required=True)
    parser.add_argument("--backup-stamp", required=True)
    parser.add_argument("--restic", default="restic")
    parser.add_argument("--with-site", action="store_true", help="Also rehearse the restored site and lead service over local TLS")
    args = parser.parse_args()

    if sys.platform != "win32" or not sys.stdin.isatty() or not sys.stderr.isatty():
        parser.error("Run this command in an interactive terminal on the authorized Windows PC.")
    repository = re.fullmatch(B2_REPOSITORY, args.repository)
    if not repository:
        parser.error("Use the HTTPS Backblaze B2 S3 endpoint and the velar-production prefix.")
    endpoint, region, bucket = repository.groups()
    if not re.fullmatch(r"[0-9a-f]{8}|[0-9a-f]{64}", args.snapshot):
        parser.error("Provide a Restic snapshot ID of 8 or 64 lowercase hex digits.")
    if not re.fullmatch(r"\d{8}T\d{6}Z", args.backup_stamp):
        parser.error("Provide the UTC backup folder stamp, such as 20261118T062216Z.")
    restic = shutil.which(args.restic)
    if restic is None:
        parser.error("Restic is missing. Install it or pass the executable path with --restic.")
    check_docker_prerequisites()
    if args.with_site:
        require_site_images()

    # The B2 check and Restic use the credentials. The Docker validator uses the original environment.
    env = {
        key: value for key, value in os.environ.items()
        if not key.upper().startswith(("RESTIC_", "AWS_", "B2_"))
    }
    env["AWS_ACCESS_KEY_ID"] = prompt_credential("B2 recovery key ID: ")
    env["AWS_SECRET_ACCESS_KEY"] = prompt_credential("B2 recovery application key: ")
    print("Checking the B2 key and its scope...", flush=True)
    verify_b2_key(env["AWS_ACCESS_KEY_ID"], env["AWS_SECRET_ACCESS_KEY"], endpoint, bucket)
    print("B2_KEY_SCOPE_OK", flush=True)
    env["AWS_DEFAULT_REGION"] = region
    env["RESTIC_PASSWORD"] = prompt_credential("Restic repository password: ")
    print("Opening the Restic repository over S3...", flush=True)
    run_restic(restic, args.repository, ["cat", "config"], env, 30, "repository check")
    print("RESTIC_REPOSITORY_OPEN_OK", flush=True)

    started = monotonic()
    with TemporaryDirectory(prefix="velar-b2-recovery-") as scratch:
        target = Path(scratch)
        snapshot_dir = f"/var/backups/velar/{args.backup_stamp}"
        print(f"Reading snapshot {args.snapshot} from B2...", flush=True)
        restore_databases(restic, args.repository, args.snapshot, snapshot_dir, target, env)
        print(f"B2_DATABASE_RESTORE_OK snapshot={args.snapshot} sha256=ok elapsed_s={monotonic() - started:.2f}", flush=True)
        if args.with_site:
            work = target / "public-services"
            work.mkdir()
            print("Streaming the service archive and selecting website and lead code files...", flush=True)
            restore_public_components(restic, args.repository, args.snapshot, snapshot_dir, target, work, env)
        del env
        subprocess.run([sys.executable, str(VALIDATOR), "--backup-dir", str(target)], check=True)
        if args.with_site:
            validate_site(work, target / "leads.sqlite3")


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, subprocess.CalledProcessError, EOFError) as exc:
        sys.exit(f"B2_WORKSTATION_DRILL_FAILED: {exc}")

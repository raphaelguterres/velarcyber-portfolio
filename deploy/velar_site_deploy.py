#!/usr/bin/python3
"""VELAR static-only deployment helper. Install locally as root after review.

Never installs or restarts Caddy, Docker, the lead API, the client portal or databases.
Requires an independently approved initial index.html checksum on the VPS.
"""
import hashlib
import http.client
import io
import json
import os
from pathlib import Path
import re
import shutil
import sys
import tarfile
import tempfile

SITE = Path("/srv/velar-v2")
INCOMING = Path("/var/lib/velar-deploy/incoming")
STATE = Path("/var/lib/velar-deploy/active.json")
INITIAL_HASH = Path("/etc/velar-deploy/initial-index.sha256")
BACKUPS = Path("/var/backups/velar/site-deploy")
ID = re.compile(r"^[0-9]{7,20}-[0-9]{1,3}$")
HASH = re.compile(r"^[0-9a-f]{64}$")
PART = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")
EXTENSIONS = {".html", ".css", ".js", ".svg", ".png", ".webp", ".jpg", ".jpeg", ".ico", ".woff2", ".txt"}
REQUIRED = {"index.html", "style.css", "responsive.css", "centered.css", "app.js", "v7-form.js"}
MAX_ARCHIVE_BYTES = 12 * 1024 * 1024
MAX_UNPACKED_BYTES = 30 * 1024 * 1024
MAX_FILES = 250


def stop(message):
    raise RuntimeError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def sha_file(path):
    return digest(path.read_bytes())


def current_state():
    if STATE.exists():
        result = json.loads(STATE.read_text(encoding="utf-8"))
        if not HASH.fullmatch(str(result.get("index_sha256", ""))):
            stop("Invalid active index checksum")
        return result
    if not INITIAL_HASH.exists():
        stop("Initial production checksum not approved on VPS")
    value = INITIAL_HASH.read_text(encoding="ascii").strip().lower()
    if not HASH.fullmatch(value):
        stop("Invalid initial production checksum")
    return {"release": None, "index_sha256": value}


def check_site():
    if SITE.is_symlink() or not SITE.is_dir():
        stop("Expected static site directory is missing or a symlink")
    index = SITE / "index.html"
    if not index.is_file() or index.is_symlink():
        stop("Expected static index.html is missing")
    state = current_state()
    if sha_file(index) != state["index_sha256"]:
        stop("Production index has drifted from approved baseline; manual review required")
    return state


def checked_target(relative):
    root = SITE
    parts = relative.split("/")
    for component in parts[:-1]:
        root = root / component
        if root.is_symlink():
            stop("Refusing symlinked site directory: " + relative)
        if root.exists() and not root.is_dir():
            stop("Non-directory in site path: " + relative)
    dest = SITE / relative
    if dest.is_symlink() or (dest.exists() and not dest.is_file()):
        stop("Refusing non-regular site target: " + relative)
    return dest


def fetch_local(path):
    conn = http.client.HTTPConnection("127.0.0.1", 8091, timeout=7)
    try:
        conn.request("GET", path, headers={"Host": "127.0.0.1", "Accept-Encoding": "identity"})
        response = conn.getresponse()
        if response.status != 200:
            stop("Loopback Nginx returned HTTP " + str(response.status) + " for " + path)
        body = response.read(MAX_UNPACKED_BYTES + 1)
        if len(body) > MAX_UNPACKED_BYTES:
            stop("Loopback response exceeded size limit")
        return body
    finally:
        conn.close()


def check_served_index():
    if digest(fetch_local("/")) != sha_file(SITE / "index.html"):
        stop("Nginx loopback does not serve the expected site directory")


def archive_files(release):
    source = INCOMING / release
    if source.is_symlink() or not source.is_dir():
        stop("Missing upload directory")
    archive = source / "site.tar.gz"
    checksum = source / "sha256.txt"
    if archive.is_symlink() or checksum.is_symlink():
        stop("Symlinked uploaded artifact")
    if not archive.is_file() or not checksum.is_file():
        stop("Missing uploaded artifact or checksum")
    if archive.stat().st_size > MAX_ARCHIVE_BYTES:
        stop("Archive exceeds limit")
    blob = archive.read_bytes()
    expected = checksum.read_text(encoding="ascii").strip().lower()
    if not HASH.fullmatch(expected) or digest(blob) != expected:
        stop("Uploaded archive checksum mismatch")
    files = {}
    total = 0
    with tarfile.open(fileobj=io.BytesIO(blob), mode="r:gz") as package:
        for member in package:
            name = member.name
            if name in (".", "./"):
                continue
            if name.startswith("./"):
                name = name[2:]
            name = name.rstrip("/") if member.isdir() else name
            parts = name.split("/")
            if (not name or name.startswith("/") or
                any(not PART.fullmatch(p) or p in (".", "..") or p.startswith(".") for p in parts)):
                stop("Invalid archive path")
            if member.isdir():
                continue
            if not member.isfile():
                stop("Archive contains links or special files")
            if Path(name).suffix.lower() not in EXTENSIONS:
                stop("Unexpected static file type")
            if name in files or len(files) >= MAX_FILES:
                stop("Duplicate or excessive number of static files")
            total += member.size
            if total > MAX_UNPACKED_BYTES or member.size < 0:
                stop("Unpacked size exceeds limit")
            stream = package.extractfile(member)
            if stream is None:
                stop("Unreadable archive file")
            data = stream.read(member.size + 1)
            if len(data) != member.size:
                stop("Truncated archive file")
            files[name] = data
    if not REQUIRED.issubset(files):
        stop("Archive is missing required site files")
    return files


def atomic_write(destination, data):
    destination.parent.mkdir(parents=True, exist_ok=True, mode=0o755)
    fd, temporary = tempfile.mkstemp(prefix=".velar-release-", dir=destination.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(temporary, 0o644)
        os.replace(temporary, destination)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def save_state(value):
    STATE.parent.mkdir(parents=True, exist_ok=True, mode=0o750)
    temporary = STATE.with_suffix(".tmp")
    with open(temporary, "w", encoding="utf-8") as stream:
        json.dump(value, stream, sort_keys=True)
        stream.flush()
        os.fsync(stream.fileno())
    os.chmod(temporary, 0o600)
    os.replace(temporary, STATE)


def restore(metadata, directory):
    for relative in sorted(metadata["files"], key=lambda p: (p == "index.html", p)):
        target = checked_target(relative)
        previous = directory / "original" / relative
        if metadata["existed"][relative]:
            if not previous.is_file() or previous.is_symlink():
                stop("Missing original backup file: " + relative)
            atomic_write(target, previous.read_bytes())
        elif target.exists():
            target.unlink()


def publish(release):
    previous = check_site()
    check_served_index()
    files = archive_files(release)
    for relative in files:
        checked_target(relative)
    backup = BACKUPS / release
    backup.mkdir(parents=True, exist_ok=False, mode=0o700)
    os.chmod(backup, 0o700)
    metadata = {"release": release, "files": sorted(files), "existed": {},
                "previous_state": previous}
    # Create complete backup before touching any live file.
    for relative in sorted(files):
        dest = checked_target(relative)
        exists = dest.is_file()
        metadata["existed"][relative] = exists
        if exists:
            original = backup / "original" / relative
            original.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            shutil.copy2(dest, original)
    (backup / "manifest.json").write_text(json.dumps(metadata, sort_keys=True), encoding="utf-8")
    touched = False
    try:
        # Publish index.html last so it never references assets not yet uploaded.
        for relative in sorted(files, key=lambda p: (p == "index.html", p)):
            dest = checked_target(relative)
            atomic_write(dest, files[relative])
            touched = True
        for relative in ("index.html", "style.css", "v7-form.js"):
            public_path = "/" if relative == "index.html" else "/" + relative
            if fetch_local(public_path) != files[relative]:
                stop("Live Nginx smoke test failed: " + relative)
        if "design-v8.css" in files and fetch_local("/design-v8.css?v=8") != files["design-v8.css"]:
            stop("New design asset did not reach Nginx")
        save_state({"release": release, "index_sha256": digest(files["index.html"])})
    except Exception:
        if touched:
            restore(metadata, backup)
            if digest(fetch_local("/")) != previous["index_sha256"]:
                stop("CRITICAL: automatic rollback smoke test failed; manual recovery required")
        raise
    print("PUBLISHED", release, "files", len(files), "localhost HTTP OK")


def rollback(release):
    active = check_site()
    if active.get("release") != release:
        stop("Rollback refused: specified release is not active")
    check_served_index()
    backup = BACKUPS / release
    manifest = backup / "manifest.json"
    if not manifest.is_file() or manifest.is_symlink():
        stop("Missing release backup")
    metadata = json.loads(manifest.read_text(encoding="utf-8"))
    if metadata.get("release") != release:
        stop("Backup release mismatch")
    old_state = metadata["previous_state"]
    restore(metadata, backup)
    if digest(fetch_local("/")) != old_state["index_sha256"]:
        stop("Rollback HTTP verification failed; manual recovery required")
    save_state(old_state)
    print("ROLLED_BACK", release, "restored previous site")


def main():
    if os.geteuid() != 0:
        stop("Must be run through explicitly approved sudo rule")
    if len(sys.argv) < 2:
        stop("Usage: velar-site-deploy status|publish RELEASE_ID|rollback RELEASE_ID")
    command = sys.argv[1]
    if command == "status" and len(sys.argv) == 2:
        state = check_site()
        check_served_index()
        print("READY: site baseline and Nginx loopback match; active release:", state.get("release") or "external")
    elif command in ("publish", "rollback") and len(sys.argv) == 3 and ID.fullmatch(sys.argv[2]):
        if command == "publish":
            publish(sys.argv[2])
        else:
            rollback(sys.argv[2])
    else:
        stop("Invalid operation or release identifier")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print("DEPLOY BLOCKED:", str(error), file=sys.stderr)
        sys.exit(1)

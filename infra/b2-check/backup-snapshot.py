import json
import os
import re
import subprocess
import tempfile
import time
from pathlib import Path

ROOT = Path("/var/backups/velar")
OUTPUT = Path("/run/velar-zabbix-backups")
REQUIRED_FILES = ("SHA256SUMS", "postgres-all.sql.gz", "leads.sqlite3", "files.tar.gz")
STALE_AFTER = 36 * 3600
# Check semanal do repositorio B2: atrasado depois de 8 dias sem sucesso.
CHECK_STALE_AFTER = 8 * 86400


def complete_backup_time():
    timestamps = []
    for directory in ROOT.glob("*T*Z"):
        if directory.is_symlink() or not directory.is_dir():
            continue
        if not re.fullmatch(r"\d{8}T\d{6}Z", directory.name):
            continue
        files = [directory / name for name in REQUIRED_FILES]
        try:
            if all(not item.is_symlink() and item.is_file() and item.stat().st_size > 0 for item in files):
                timestamps.append(int(files[0].stat().st_mtime))
        except FileNotFoundError:
            continue
    return max(timestamps, default=None)


def last_marker(unit, marker):
    try:
        lines = subprocess.check_output(
            [
                "/usr/bin/journalctl", f"--unit={unit}", f"--grep=^{marker}$",
                "--lines=1", "--no-pager", "--output=json", "--output-fields=MESSAGE",
            ],
            text=True,
            timeout=8,
        ).splitlines()
        if lines:
            return int(json.loads(lines[-1])["__REALTIME_TIMESTAMP"]) // 1_000_000
    except (subprocess.SubprocessError, ValueError, KeyError):
        return None
    return None


def last_b2_success():
    return last_marker("velar-b2-upload.service", "B2_UPLOAD_OK")


def freshness(timestamp, now, stale_after=STALE_AFTER):
    if timestamp is None or timestamp > now:
        return {"last_success": None, "age_seconds": None, "status": "unknown"}
    age = now - timestamp
    return {"last_success": timestamp, "age_seconds": age, "status": "stale" if age > stale_after else "ok"}


def b2_check(now):
    """Resultado do velar-b2-check: failed se a ultima execucao falhou depois do ultimo sucesso."""
    ok = last_marker("velar-b2-check.service", "B2_CHECK_OK")
    state = freshness(ok, now, CHECK_STALE_AFTER)
    try:
        props = dict(
            line.split("=", 1) for line in subprocess.check_output(
                ["/usr/bin/systemctl", "show", "velar-b2-check.service",
                 "--property=Result", "--property=ExecMainExitTimestampMonotonic",
                 "--property=ExecMainExitTimestamp"],
                text=True, timeout=5,
            ).splitlines() if "=" in line
        )
    except (OSError, subprocess.SubprocessError, ValueError):
        return state
    finished = props.get("ExecMainExitTimestampMonotonic", "0") not in ("", "0")
    if finished and props.get("Result") not in ("success", None):
        state["status"] = "failed"
    return state


def zabbix_coverage():
    try:
        result = subprocess.check_output(
            ["/usr/local/sbin/velar-zabbix-recovery", "status"], text=True, timeout=3,
            stderr=subprocess.DEVNULL,
        )
        state = json.loads(result)["status"]
        if state in {"ok", "atrasado", "sem_backup", "sem_cobertura"}:
            return {"status": state}
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError):
        pass
    return {"status": "unknown"}


def main():
    local = complete_backup_time()
    offsite = last_b2_success()
    now = int(time.time())
    snapshot = {"local": freshness(local, now), "b2": freshness(offsite, now), "zabbix": zabbix_coverage(),
                "b2_check": b2_check(now)}
    with tempfile.NamedTemporaryFile(mode="w", dir=OUTPUT, delete=False) as handle:
        temporary = Path(handle.name)
        try:
            json.dump(snapshot, handle, separators=(",", ":"))
            handle.write("\n")
            handle.flush()
            os.fchmod(handle.fileno(), 0o640)
            temporary.replace(OUTPUT / "snapshot.json")
        finally:
            temporary.unlink(missing_ok=True)


if __name__ == "__main__":
    main()

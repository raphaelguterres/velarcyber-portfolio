"""Gera somente os agregados do escritório. Executado via stdin na VPS."""

from datetime import datetime
import json
from os import fstat
from pathlib import Path
import re
import subprocess
from time import time


DOCKER = "/usr/bin/docker"
HOSTS = "('VELAR VPS', 'VELAR public website')"
QUERY = f"""
BEGIN READ ONLY;
SET LOCAL statement_timeout = '4s';
SELECT CASE WHEN (
    SELECT count(*) FROM public.hosts WHERE status = 0 AND host IN {HOSTS}
) = 2 THEN json_build_array(
    count(*) FILTER (WHERE p.severity = 0),
    count(*) FILTER (WHERE p.severity = 1),
    count(*) FILTER (WHERE p.severity = 2),
    count(*) FILTER (WHERE p.severity = 3),
    count(*) FILTER (WHERE p.severity = 4),
    count(*) FILTER (WHERE p.severity = 5)
) END
FROM public.problem p
JOIN public.triggers t ON t.triggerid = p.objectid AND t.status = 0
WHERE p.source = 0 AND p.object = 0 AND p.r_eventid IS NULL
  AND EXISTS (
    SELECT 1 FROM public.functions f
    JOIN public.items i ON i.itemid = f.itemid
    JOIN public.hosts h ON h.hostid = i.hostid
    WHERE f.triggerid = t.triggerid AND h.status = 0 AND h.host IN {HOSTS}
  );
COMMIT;
"""


def command(*args, sudo=False, timeout=5):
    try:
        return subprocess.check_output(
            (["/usr/bin/sudo", "-n"] if sudo else []) + list(args),
            stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=timeout,
        ).decode("utf-8").strip()
    except (OSError, subprocess.SubprocessError, UnicodeError):
        return ""


def read_snapshot(collector):
    directory = Path("/run") / f"velar-zabbix-{collector}"
    path = directory / "snapshot.json"
    try:
        with path.open(encoding="utf-8") as snapshot:
            # Use the mtime of the file actually opened, even on atomic replacement.
            collected = int(fstat(snapshot.fileno()).st_mtime)
            data = json.load(snapshot)
    except (OSError, ValueError):
        try:
            # Stat, read, and stat again to detect replacement during the privileged read.
            before = command("/usr/bin/stat", "-c", "%i:%Y:%s", str(path), sudo=True)
            data = json.loads(command("/usr/bin/cat", str(path), sudo=True))
            after = command("/usr/bin/stat", "-c", "%i:%Y:%s", str(path), sudo=True)
            if not before or before != after:
                return None, {}
            collected = int(before.split(":")[1])
        except (IndexError, ValueError):
            return None, {}
    return (collected, data) if isinstance(data, dict) else (None, {})


def docker_counts():
    _, data = read_snapshot("docker")
    fields = [data.get(key) for key in ("collected_at", "total", "running", "unhealthy")]
    if not all(type(value) is int and value >= 0 for value in fields):
        return None
    observed, total, running, unhealthy = fields
    if running > total or unhealthy > total:
        return None
    return {"at": observed, "total": total, "running": running, "unhealthy": unhealthy}


def backup_dates():
    observed, data = read_snapshot("backups")
    output = {}
    if observed:
        output["at"] = observed
        for key in ("local", "b2"):
            record = data.get(key)
            stamp = record.get("last_success") if isinstance(record, dict) else None
            output[key] = stamp if type(stamp) is int and stamp > 0 else None
    try:
        checked = json.loads(command("/usr/local/sbin/velar-zabbix-recovery", "status", sudo=True))
        captured = checked.get("capturado_em_utc")
        if checked.get("status") in ("ok", "atrasado") and isinstance(captured, str):
            stamp = datetime.fromisoformat(captured)
            if stamp.tzinfo:
                output["zabbix"] = int(stamp.timestamp())
                output["zabbixAt"] = int(time())
    except (AttributeError, ValueError):
        pass
    return output or None


def alert_counts():
    selector = (
        DOCKER, "ps", "-q", "--filter", "label=com.docker.compose.project=velar-zabbix-vps",
        "--filter", "label=com.docker.compose.service=database",
    )
    container = command(*selector)
    use_sudo = not container
    if use_sudo:
        container = command(*selector, sudo=True)
    if not re.fullmatch(r"[0-9a-f]{12}", container):
        return None
    result = command(DOCKER, "exec", container, "psql", "-XqAt", "-v", "ON_ERROR_STOP=1",
                     "-U", "zabbix", "-d", "zabbix", "-c", QUERY, sudo=use_sudo, timeout=7)
    try:
        counts = json.loads(result)
    except ValueError:
        return None
    if not isinstance(counts, list) or len(counts) != 6 or not all(
        type(value) is int and value >= 0 for value in counts
    ):
        return None
    return {"at": int(time()), "counts": counts}


if __name__ == "__main__":
    report = {"docker": docker_counts(), "backups": backup_dates(), "alerts": alert_counts()}
    print(json.dumps({**report, "now": int(time())}))

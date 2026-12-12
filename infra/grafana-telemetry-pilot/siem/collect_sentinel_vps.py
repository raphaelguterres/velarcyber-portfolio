"""Collect and send one bounded batch from the local VELAR VPS journal."""

import argparse
import base64
from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import hashlib
import hmac
import http.client
import io
import json
import os
from pathlib import Path
import re
import sqlite3
import stat
import subprocess
import sys
import time
from urllib.parse import urlencode
from uuid import UUID, uuid4

from export_sentinel_events import (
    BEARER,
    MAX_TOKEN_BYTES,
    RULE_ID,
    STABLE_EVENT_STREAM,
    endpoint_address,
    reserve_quota,
    send_once,
    wait_time,
)
from prepare_sentinel_payload import build_batch, unique_object
from sanitize_ssh_journal import (
    CURSOR,
    HEARTBEAT_UNIT,
    MACHINE_ID,
    MAX_JOURNAL_LINE_BYTES,
    SOURCE_TIMESTAMP,
    SSH_UNITS,
    read_key,
    sanitize_record,
)
from prepare_sentinel_payload import JOB, STABLE_EVENT_ID_PREFIX
from vps_sources import SUDO_IDENTIFIER, default_file_sources, read_new_lines


ENVIRONMENT = "vps-pilot"
AUTHORITY = "login.microsoftonline.com"
TOKEN_SCOPE = "https://monitor.azure.com/.default"
# The timer runs every minute: 1,440 heartbeats a day plus the other signals.
DAILY_EVENTS = 4000
DAILY_BYTES = 1_048_576
SIGNAL_EVENTS_PER_DAY = 2400
HTTP_EVENTS_PER_DAY = 1200
# Signals an outsider cannot mass-produce and that mean access was used. They are sent
# first, may evict noise from a full outbox, and keep a share of the daily quota that
# noise (SSH failures, Fail2ban, HTTP errors) cannot spend.
PRIORITY_EVENTS = ("ssh_auth_success", "sudo_command", "sudo_denied", "sudo_auth_failure")
PRIORITY_RESERVE = 400
NOISE_EVENTS_PER_DAY = SIGNAL_EVENTS_PER_DAY - PRIORITY_RESERVE
PRIORITY_SQL = "event_type IN ({})".format(", ".join(f"'{event}'" for event in PRIORITY_EVENTS))
MAX_SCAN = 1024
MAX_FILE_SCAN = 1024
MAX_OUTBOX = 2048
MAX_BATCH = 100
MAX_ATTEMPTS_PER_EVENT = 3
MAX_AGE = 24 * 60 * 60
NETWORK_TIMEOUT = 10
MAX_CONFIG_BYTES = 8192
MAX_CERT_BYTES = 16384
MAX_TOKEN_RESPONSE = 65536


@dataclass(frozen=True)
class Config:
    tenant_id: str
    client_id: str
    endpoint: str
    rule_id: str
    certificate_der: Path
    private_key_pem: Path
    event_id_key_file: Path
    state_db: Path


def protected_path(path, *, directory=False):
    mode = path.lstat()
    valid_type = stat.S_ISDIR(mode.st_mode) if directory else stat.S_ISREG(mode.st_mode)
    if not valid_type or mode.st_uid != 0 or mode.st_mode & 0o077:
        raise ValueError("expected a root-only file or directory")


def absolute_path(value):
    path = Path(value)
    if not path.is_absolute():
        raise ValueError("configured paths must be absolute")
    return path


def load_config(path):
    protected_path(path)
    with path.open("rb") as source:
        raw = source.read(MAX_CONFIG_BYTES + 1)
    if len(raw) > MAX_CONFIG_BYTES:
        raise ValueError("configuration exceeds size limit")
    fields = json.loads(raw, object_pairs_hook=unique_object)
    if not isinstance(fields, dict) or fields.keys() != Config.__annotations__.keys():
        raise ValueError("unexpected configuration fields")
    if any(not isinstance(value, str) or not value for value in fields.values()):
        raise ValueError("configuration values must be nonempty strings")
    for name in ("tenant_id", "client_id"):
        identifier = UUID(fields[name])
        if not identifier.int:
            raise ValueError("tenant and application IDs must be nonempty")
        fields[name] = str(identifier)
    if not RULE_ID.fullmatch(fields["rule_id"]):
        raise ValueError("invalid immutable data collection rule ID")
    endpoint_address(fields["endpoint"], mock=False)
    for name in ("certificate_der", "private_key_pem", "event_id_key_file", "state_db"):
        fields[name] = absolute_path(fields[name])
    config = Config(**fields)
    protected_path(config.private_key_pem)
    protected_path(config.event_id_key_file)
    protected_path(config.state_db.parent, directory=True)
    if os.path.lexists(config.state_db):
        protected_path(config.state_db)
    return config


def b64url(data):
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def jwt_section(data):
    return b64url(json.dumps(data, separators=(",", ":")).encode("ascii"))


def token_path(config):
    return f"/{config.tenant_id}/oauth2/v2.0/token"


def validate_certificate(config):
    certificate_key = subprocess.run(
        ["openssl", "x509", "-inform", "DER", "-in", str(config.certificate_der), "-noout", "-pubkey"],
        stdin=subprocess.DEVNULL, capture_output=True, timeout=5, check=True,
    ).stdout
    private_key = subprocess.run(
        ["openssl", "pkey", "-in", str(config.private_key_pem), "-pubout"],
        stdin=subprocess.DEVNULL, capture_output=True, timeout=5, check=True,
    ).stdout
    if not certificate_key or certificate_key != private_key:
        raise ValueError("the client certificate does not match the private key")
    subprocess.run(["openssl", "x509", "-inform", "DER", "-in", str(config.certificate_der),
                    "-noout", "-checkend", "0"], stdin=subprocess.DEVNULL,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5, check=True)


def client_assertion(config):
    with config.certificate_der.open("rb") as source:
        certificate = source.read(MAX_CERT_BYTES + 1)
    if not certificate or len(certificate) > MAX_CERT_BYTES:
        raise ValueError("certificate is missing or exceeds size limit")
    now = int(time.time())
    header = {
        "alg": "PS256",
        "typ": "JWT",
        "x5t#S256": b64url(hashlib.sha256(certificate).digest()),
    }
    claims = {
        "aud": f"https://{AUTHORITY}{token_path(config)}",
        "iss": config.client_id,
        "sub": config.client_id,
        "jti": str(uuid4()),
        "nbf": now,
        "iat": now,
        "exp": now + 300,
    }
    signed = f"{jwt_section(header)}.{jwt_section(claims)}"
    result = subprocess.run(
        ["openssl", "dgst", "-sha256", "-sign", str(config.private_key_pem),
         "-sigopt", "rsa_padding_mode:pss", "-sigopt", "rsa_pss_saltlen:digest"],
        input=signed.encode("ascii"), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        timeout=5, check=True,
    )
    return f"{signed}.{b64url(result.stdout)}"


def access_token(config):
    body = urlencode({
        "client_id": config.client_id,
        "scope": TOKEN_SCOPE,
        "grant_type": "client_credentials",
        "client_assertion_type": "urn:ietf:params:oauth:client-assertion-type:jwt-bearer",
        "client_assertion": client_assertion(config),
    })
    with closing(http.client.HTTPSConnection(AUTHORITY, timeout=NETWORK_TIMEOUT)) as client:
        client.request("POST", token_path(config), body, {"Content-Type": "application/x-www-form-urlencoded"})
        with closing(client.getresponse()) as response:
            if response.status != 200:
                raise ValueError("token request was rejected")
            raw = response.read(MAX_TOKEN_RESPONSE + 1)
    if len(raw) > MAX_TOKEN_RESPONSE:
        raise ValueError("token response exceeds size limit")
    token = json.loads(raw)["access_token"].encode("ascii")
    if len(token) > MAX_TOKEN_BYTES or not BEARER.fullmatch(token):
        raise ValueError("token response is invalid")
    return token.decode("ascii")


def journal_command(options):
    command = ["journalctl", "--quiet", "--no-pager", "--output=json",
               "--output-fields=MESSAGE,_SYSTEMD_UNIT,_MACHINE_ID,SYSLOG_IDENTIFIER,_UID,_COMM"]
    # Matches on one field are ORed; "+" adds the sudo identifier as an alternative.
    command.extend(f"_SYSTEMD_UNIT={unit}" for unit in (*SSH_UNITS, HEARTBEAT_UNIT))
    command.extend(("+", f"SYSLOG_IDENTIFIER={SUDO_IDENTIFIER}"))
    command.extend(options)
    return command


def journal_rows(options, limit):
    command = journal_command(options)
    with subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL) as process:
        try:
            rows = []
            for _ in range(limit):
                line = process.stdout.readline(MAX_JOURNAL_LINE_BYTES + 1)
                if not line:
                    if process.wait(timeout=5):
                        raise ValueError("could not read the local journal")
                    break
                if len(line) > MAX_JOURNAL_LINE_BYTES:
                    raise ValueError("journal record exceeds size limit")
                rows.append(json.loads(line, object_pairs_hook=unique_object))
            return rows
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    process.kill()


def journal_identity(row, machine):
    cursor = row.get("__CURSOR")
    timestamp = row.get("__REALTIME_TIMESTAMP")
    if (row.get("_MACHINE_ID") != machine or not isinstance(cursor, str) or not CURSOR.fullmatch(cursor)
            or not isinstance(timestamp, str) or not SOURCE_TIMESTAMP.fullmatch(timestamp)):
        raise ValueError("invalid local journal identity")
    return cursor, int(timestamp)


def setup(db):
    db.executescript("""
        CREATE TABLE IF NOT EXISTS checkpoint (
            singleton INTEGER PRIMARY KEY CHECK(singleton = 1),
            cursor TEXT,
            since_us INTEGER NOT NULL
        );
        CREATE TABLE IF NOT EXISTS outbox (
            sequence INTEGER PRIMARY KEY,
            event_id TEXT UNIQUE NOT NULL,
            event_type TEXT NOT NULL,
            payload BLOB NOT NULL,
            source_us INTEGER NOT NULL,
            attempts INTEGER NOT NULL DEFAULT 0 CHECK(attempts >= 0),
            not_before INTEGER NOT NULL DEFAULT 0,
            sending INTEGER NOT NULL DEFAULT 0 CHECK(sending IN (0, 1))
        );
        CREATE TABLE IF NOT EXISTS auth_usage (
            utc_day TEXT PRIMARY KEY,
            reserved_records INTEGER NOT NULL CHECK(reserved_records >= 0)
        );
        CREATE TABLE IF NOT EXISTS file_checkpoint (
            source TEXT PRIMARY KEY,
            inode INTEGER NOT NULL,
            offset INTEGER NOT NULL CHECK(offset >= 0)
        );
        CREATE TABLE IF NOT EXISTS source_usage (
            utc_day TEXT NOT NULL,
            source TEXT NOT NULL,
            staged INTEGER NOT NULL CHECK(staged >= 0),
            PRIMARY KEY (utc_day, source)
        );
    """)


def save_checkpoint(db, cursor, since_us):
    db.execute("INSERT INTO checkpoint VALUES (1, ?, ?) ON CONFLICT(singleton) "
               "DO UPDATE SET cursor=excluded.cursor, since_us=excluded.since_us", (cursor, since_us))


def tail_checkpoint(db, machine):
    now_us = time.time_ns() // 1000
    tail = journal_rows(["--lines=1"], 2)
    if tail:
        cursor, stamp = journal_identity(tail[-1], machine)
    else:
        cursor, stamp = None, now_us
    with db:
        save_checkpoint(db, cursor, stamp)


def enqueue(db, event, stamp, now, size, metrics):
    """Queue one sanitized event inside the caller's transaction. Returns the new outbox size."""
    if stamp < (now - MAX_AGE) * 1_000_000 or stamp > (now + 300) * 1_000_000:
        metrics["dropped"] += 1
        return size
    event_id, event_type = event["EventId"], event["Event"]
    if db.execute("SELECT 1 FROM outbox WHERE event_id=?", (event_id,)).fetchone():
        return size
    if size >= MAX_OUTBOX:
        metrics["dropped"] += 1
        if event_type == "collector_heartbeat":
            # Make room by dropping the oldest noise, then the oldest heartbeat; never a priority signal.
            victim = (f"SELECT sequence FROM outbox WHERE NOT {PRIORITY_SQL} "
                      "ORDER BY (event_type = 'collector_heartbeat'), sequence LIMIT 1")
        elif event_type in PRIORITY_EVENTS:
            victim = (f"SELECT sequence FROM outbox WHERE NOT {PRIORITY_SQL} "
                      "AND event_type <> 'collector_heartbeat' ORDER BY sequence LIMIT 1")
        else:
            return size
        if not db.execute(f"DELETE FROM outbox WHERE sequence = ({victim})").rowcount:
            return size
        size -= 1
    payload = json.dumps(event, separators=(",", ":")).encode("ascii")
    db.execute("INSERT INTO outbox (event_id, event_type, payload, source_us) VALUES (?, ?, ?, ?)",
               (event_id, event_type, payload, stamp))
    metrics["queued"] += 1
    return size + 1


def stage_events(db, records, machine, key, since_us, cursor, now, metrics):
    size = db.execute("SELECT COUNT(*) FROM outbox").fetchone()[0]
    initial_floor = since_us if cursor is None else 0
    with db:
        for record in records:
            position, stamp = journal_identity(record, machine)
            cursor, since_us = position, stamp
            metrics["read"] += 1
            if stamp <= initial_floor:
                continue
            event = sanitize_record(record, ENVIRONMENT, key)
            if event is None:
                continue
            size = enqueue(db, event, stamp, now, size, metrics)
        save_checkpoint(db, cursor, since_us)


def file_event(machine, key, source, inode, offset, stamp, event_type):
    identity = f"velar-file/v1\0{machine}\0{source}\0{inode}\0{offset}".encode("ascii")
    source_time = datetime.fromtimestamp(stamp / 1_000_000, timezone.utc)
    return {
        "TimeGenerated": source_time.isoformat(timespec="microseconds").replace("+00:00", "Z"),
        "Job": JOB,
        "Environment": ENVIRONMENT,
        "Event": event_type,
        "EventId": STABLE_EVENT_ID_PREFIX + hmac.digest(key, identity, "sha256").hex(),
    }


def http_allowance(db, today):
    row = db.execute("SELECT staged FROM source_usage WHERE utc_day=? AND source='http'", (today,)).fetchone()
    return max(0, HTTP_EVENTS_PER_DAY - (row[0] if row else 0))


def collect_file(db, machine, key, now, metrics, source):
    saved = db.execute("SELECT inode, offset FROM file_checkpoint WHERE source=?", (source.name,)).fetchone()
    inode, offset = saved if saved else (None, 0)
    result = read_new_lines(source.path, inode, offset, MAX_FILE_SCAN)
    if result is None:
        # A moved or never-created log would silently stop that detection source.
        metrics["source_missing"] = 1
        return
    if result.status == "initialized":
        metrics["initialized"] = 1
    elif result.status in ("rotated", "truncated"):
        metrics["file_rotated"] = 1
    metrics["dropped"] += result.skipped
    today = datetime.fromtimestamp(now, timezone.utc).date().isoformat()
    size = db.execute("SELECT COUNT(*) FROM outbox").fetchone()[0]
    with db:
        http_left = http_allowance(db, today)
        http_staged = 0
        for position, line in result.lines:
            metrics["read"] += 1
            parsed = source.parse(line)
            if parsed is None:
                continue
            stamp, event_type = parsed
            if event_type.startswith("http_"):
                if http_staged >= http_left:
                    metrics["http_capped"] += 1
                    continue
                http_staged += 1
            event = file_event(machine, key, source.name, result.inode, position, stamp, event_type)
            size = enqueue(db, event, stamp, now, size, metrics)
        if http_staged:
            db.execute("INSERT INTO source_usage VALUES (?, 'http', ?) ON CONFLICT(utc_day, source) "
                       "DO UPDATE SET staged=staged+excluded.staged", (today, http_staged))
        db.execute("INSERT INTO file_checkpoint VALUES (?, ?, ?) ON CONFLICT(source) "
                   "DO UPDATE SET inode=excluded.inode, offset=excluded.offset",
                   (source.name, result.inode, result.offset))


def collect_files(db, machine, key, now, metrics, sources=None):
    for source in sources if sources is not None else default_file_sources():
        try:
            collect_file(db, machine, key, now, metrics, source)
        except (OSError, ValueError, sqlite3.Error):
            # One unreadable log must not stop SSH and heartbeat delivery.
            metrics["source_error"] = 1


def collect(db, machine, key, now, metrics):
    checkpoint = db.execute("SELECT cursor, since_us FROM checkpoint WHERE singleton=1").fetchone()
    if checkpoint is None:
        tail_checkpoint(db, machine)
        metrics["initialized"] = 1
        return
    cursor, since_us = checkpoint
    if cursor is None:
        rows = journal_rows([f"--since=@{since_us // 1_000_000}"], MAX_SCAN)
    else:
        rows = journal_rows([f"--cursor={cursor}"], MAX_SCAN + 1)
        if not rows or journal_identity(rows[0], machine)[0] != cursor:
            tail_checkpoint(db, machine)
            metrics["cursor_reset"] = 1
            return
        rows = rows[1:]
    metrics["scan_limited"] = int(len(rows) == MAX_SCAN)
    stage_events(db, rows, machine, key, since_us, cursor, now, metrics)


def recover_queue(db, now, metrics):
    with db:
        metrics["uncertain"] += db.execute("DELETE FROM outbox WHERE sending=1").rowcount
        metrics["dropped"] += db.execute("DELETE FROM outbox WHERE source_us < ?",
                                        ((now - MAX_AGE) * 1_000_000,)).rowcount


def select_batch(db, now, today):
    auth_used = db.execute("SELECT reserved_records FROM auth_usage WHERE utc_day=?", (today,)).fetchone()
    signals_used = auth_used[0] if auth_used else 0
    auth_remaining = max(0, SIGNAL_EVENTS_PER_DAY - signals_used)
    noise_remaining = max(0, NOISE_EVENTS_PER_DAY - signals_used)
    usage = None
    if db.execute("SELECT 1 FROM sqlite_master WHERE name='daily_usage' AND type='table'").fetchone():
        usage = db.execute("SELECT reserved_bytes, reserved_records FROM daily_usage WHERE utc_day=?",
                           (today,)).fetchone()
    used_bytes, used_records = usage or (0, 0)
    if not all(isinstance(value, int) and value >= 0 for value in (used_bytes, used_records)):
        raise ValueError("invalid daily usage counters")
    remaining_bytes = DAILY_BYTES - used_bytes
    remaining_events = max(0, min(MAX_BATCH, DAILY_EVENTS - used_records))
    heartbeats = db.execute("SELECT sequence, payload FROM outbox WHERE sending=0 "
                            "AND not_before <= ? AND event_type='collector_heartbeat' "
                            "ORDER BY sequence DESC LIMIT ?", (now, remaining_events)).fetchall()
    signal_slots = min(auth_remaining, remaining_events - len(heartbeats))
    priority = db.execute("SELECT sequence, payload FROM outbox WHERE sending=0 AND not_before <= ? "
                          f"AND {PRIORITY_SQL} ORDER BY sequence LIMIT ?", (now, signal_slots)).fetchall()
    noise = db.execute("SELECT sequence, payload FROM outbox WHERE sending=0 AND not_before <= ? "
                       f"AND event_type<>'collector_heartbeat' AND NOT {PRIORITY_SQL} ORDER BY sequence LIMIT ?",
                       (now, min(noise_remaining, signal_slots - len(priority)))).fetchall()
    auth = priority + noise
    batch = []
    size = 1  # JSON array overhead is one net byte after counting each row delimiter.
    for item in heartbeats + auth:
        size += len(item[1]) + 1
        if size > remaining_bytes:
            break
        batch.append(item)
    return batch, max(0, len(batch) - len(heartbeats))


def claim_batch(db, batch, auth_count, today):
    with db:
        db.executemany("UPDATE outbox SET sending=1, attempts=attempts+1 WHERE sequence=?",
                       ((sequence,) for sequence, _ in batch))
        db.execute("INSERT INTO auth_usage VALUES (?, ?) ON CONFLICT(utc_day) DO UPDATE "
                   "SET reserved_records=reserved_records+excluded.reserved_records", (today, auth_count))


def retry_deadline(headers, now):
    short_delay = wait_time(headers, 60)
    if short_delay is not None:
        return now + int(short_delay) + 1
    if len(headers) == 1:
        value = headers[0].strip()
        if re.fullmatch(r"[0-9]{1,10}", value):
            delay = int(value)
            return now + delay + 1 if delay <= MAX_AGE else None
        try:
            deadline = parsedate_to_datetime(value)
            if deadline.tzinfo is not None:
                wait_until = int(deadline.timestamp()) + 1
                return max(now + 61, wait_until) if wait_until <= now + MAX_AGE else None
        except (TypeError, ValueError, OverflowError, OSError):
            pass
    return None


def finish_batch(db, batch, result, now, metrics):
    items = [(sequence,) for sequence, _ in batch]
    metrics["http_status"] = result.http_status or 0
    metrics["attempts"] = 1
    repeatable = result.status in ("connection_failed", "throttled") or (
        result.status == "rejected" and result.http_status in (401, 403)
    )
    with db:
        if repeatable:
            deadline = retry_deadline(result.retry_after, now)
            # A long or malformed Retry-After is never retried early.
            if deadline is not None:
                retried = db.executemany("UPDATE outbox SET sending=0, not_before=? "
                                         "WHERE sequence=? AND attempts < ?",
                                         ((deadline, sequence, MAX_ATTEMPTS_PER_EVENT)
                                          for sequence, _ in batch))
                metrics["retry_pending"] += retried.rowcount
            metrics["dropped"] += db.execute("DELETE FROM outbox WHERE sending=1").rowcount
        else:
            db.executemany("DELETE FROM outbox WHERE sequence=?", items)
            if result.status == "accepted":
                metrics["sent"] += len(items)
            elif result.status == "ambiguous_delivery":
                metrics["uncertain"] += len(items)
            else:
                metrics["dropped"] += len(items)


def send_pending(db, config, metrics):
    now = int(time.time())
    today = datetime.fromtimestamp(now, timezone.utc).date().isoformat()
    items, auth_count = select_batch(db, now, today)
    if not items:
        metrics["quota_limited"] = int(db.execute(
            "SELECT EXISTS(SELECT 1 FROM outbox WHERE sending=0 AND not_before <= ?)", (now,)
        ).fetchone()[0])
        return
    batch, records = build_batch(io.BytesIO(b"\n".join(row for _, row in items)), ENVIRONMENT,
                                 stable_event_id=True)
    token = access_token(config)
    if datetime.now(timezone.utc).date().isoformat() != today:
        return  # Preserve per-category quota accounting if OAuth crossed midnight UTC.
    if not reserve_quota(config.state_db, len(batch), records, DAILY_BYTES, DAILY_EVENTS):
        metrics["quota_limited"] = 1
        return
    claim_batch(db, items, auth_count, today)
    address = endpoint_address(config.endpoint, mock=False)
    path = f"/dataCollectionRules/{config.rule_id}/streams/{STABLE_EVENT_STREAM}?api-version=2023-01-01"
    headers = {"Content-Type": "application/json", "Authorization": "Bearer " + token}
    result = send_once(http.client.HTTPSConnection(*address, timeout=NETWORK_TIMEOUT), path, batch, headers)
    finished_at = int(time.time())
    finish_batch(db, items, result, finished_at, metrics)


@contextmanager
def state_lock(path):
    import fcntl

    with path.with_name(path.name + ".lock").open("a+b") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def new_metrics():
    return dict.fromkeys(("initialized", "dry_run", "cursor_reset", "scan_limited", "read", "queued",
                          "dropped", "uncertain", "pending", "sent", "attempts", "http_status",
                          "quota_limited", "retry_pending", "http_capped", "file_rotated",
                          "source_error", "source_missing", "error"), 0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true")
    mode.add_argument("--initialize", action="store_true")
    args = parser.parse_args()
    os.umask(0o077)
    metrics = new_metrics()
    try:
        config = load_config(args.config)
        key = read_key(config.event_id_key_file)
        machine = Path("/etc/machine-id").read_text(encoding="ascii").strip()
        if not MACHINE_ID.fullmatch(machine) or machine == "0" * 32:
            raise ValueError("invalid local machine identifier")
        if args.dry_run:
            validate_certificate(config)
            tail = journal_rows(["--lines=1"], 2)
            if tail:
                journal_identity(tail[-1], machine)
            metrics["dry_run"] = 1
        else:
            with state_lock(config.state_db), closing(sqlite3.connect(config.state_db, timeout=5)) as db:
                db.execute("PRAGMA synchronous=FULL")
                setup(db)
                if args.initialize:
                    if not db.execute("SELECT 1 FROM checkpoint WHERE singleton=1").fetchone():
                        tail_checkpoint(db, machine)
                        metrics["initialized"] = 1
                else:
                    now = int(time.time())
                    recover_queue(db, now, metrics)
                    collect(db, machine, key, now, metrics)
                    collect_files(db, machine, key, now, metrics)
                    try:
                        send_pending(db, config, metrics)
                    finally:
                        metrics["pending"] = db.execute("SELECT COUNT(*) FROM outbox").fetchone()[0]
    except (OSError, ValueError, KeyError, TypeError, AttributeError, sqlite3.Error,
            subprocess.SubprocessError, http.client.HTTPException):
        # Exceptions from journals or authentication can contain sensitive source text.
        metrics["error"] = 1
    print(json.dumps(metrics, separators=(",", ":")))
    return int(bool(metrics["error"] or metrics["uncertain"] or metrics["cursor_reset"]
                    or metrics["source_error"] or metrics["source_missing"] or (metrics["attempts"] and not metrics["sent"])))


if __name__ == "__main__":
    sys.exit(main())

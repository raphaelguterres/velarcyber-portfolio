"""Send one validated, sanitized SSH batch to Azure Monitor Logs Ingestion."""

import argparse
from contextlib import closing, suppress
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
import http.client
import json
from pathlib import Path
import re
import sqlite3
import sys
import time
from urllib.parse import urlsplit

from prepare_sentinel_payload import ENVIRONMENTS, UTC_TIMESTAMP, build_batch, unique_object


DEFAULT_STREAM = "Custom-VelarSshSanitized_CL"
STABLE_EVENT_STREAM = "Custom-VelarSshSanitizedV2"
MAX_RETRY_WAIT = 60
MAX_TIMEOUT = 60
MAX_TOKEN_BYTES = 16384
PILOT_DAILY_RECORD_LIMIT = 2000
PILOT_DAYS = 14
MAX_PILOT_APPROVAL_BYTES = 4096
MAX_SQLITE_INTEGER = (1 << 63) - 1
AZURE_HOST = re.compile(
    r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+ingest\.monitor\.azure\.com"
)
RULE_ID = re.compile(r"dcr-[0-9a-fA-F]{32}")
STREAM_NAME = re.compile(r"Custom-[A-Za-z][A-Za-z0-9_]{0,254}")
BEARER = re.compile(rb"[A-Za-z0-9._~+/\-]+=*")


@dataclass(frozen=True)
class Attempt:
    status: str
    http_status: int | None = None
    retry_after: tuple[str, ...] = ()


@dataclass(frozen=True)
class PilotApproval:
    address: tuple[str, int]
    rule_id: str
    starts_at: datetime
    ends_at: datetime

    def allows(self, instant):
        return self.starts_at <= instant < self.ends_at


def endpoint_address(endpoint, mock):
    if re.search(r"[\x00-\x20\x7f?#]", endpoint):
        raise ValueError("endpoint must contain only a scheme, host and optional port")
    try:
        url = urlsplit(endpoint)
        host, port = url.hostname, url.port
    except ValueError:
        raise ValueError("endpoint address is invalid") from None
    authority = host if port is None else f"{host}:{port}"
    if host is None or url.path not in ("", "/") or url.netloc.lower() != authority:
        raise ValueError("endpoint must contain only a scheme, host and optional port")
    if mock:
        if url.scheme == "http" and host == "127.0.0.1" and port:
            return host, port
        raise ValueError("mock API requires HTTP on 127.0.0.1 with an explicit port")
    if url.scheme == "https" and AZURE_HOST.fullmatch(host) and port in (None, 443):
        return host, 443
    raise ValueError("live API requires HTTPS on an Azure Monitor ingestion host")


def read_pilot_approval(path):
    try:
        with Path(path).open("rb") as source:
            raw = source.read(MAX_PILOT_APPROVAL_BYTES + 1)
        if len(raw) > MAX_PILOT_APPROVAL_BYTES:
            raise ValueError
        approval = json.loads(raw, object_pairs_hook=unique_object)
        if not isinstance(approval, dict) or approval.keys() != {
            "endpoint", "rule_id", "starts_at", "ends_at",
        }:
            raise ValueError
        if not all(isinstance(value, str) for value in approval.values()):
            raise ValueError
        if not RULE_ID.fullmatch(approval["rule_id"]):
            raise ValueError
        if not all(UTC_TIMESTAMP.fullmatch(approval[field]) for field in ("starts_at", "ends_at")):
            raise ValueError
        start = datetime.fromisoformat(approval["starts_at"].replace("Z", "+00:00"))
        end = datetime.fromisoformat(approval["ends_at"].replace("Z", "+00:00"))
        if not timedelta(0) < end - start <= timedelta(days=PILOT_DAYS):
            raise ValueError
        return PilotApproval(endpoint_address(approval["endpoint"], False), approval["rule_id"], start, end)
    except (OSError, ValueError, RecursionError):
        raise ValueError("invalid pilot approval file; expected one approved UTC window and destination") from None


def active_pilot(path, approval):
    try:
        return read_pilot_approval(path) == approval and approval.allows(datetime.now(timezone.utc))
    except ValueError:
        return False


def read_bearer(path):
    try:
        with Path(path).open("rb") as source:
            content = source.read(MAX_TOKEN_BYTES + 1)
    except OSError:
        raise ValueError("could not read bearer token file") from None
    token = content.strip()
    if len(content) > MAX_TOKEN_BYTES or not BEARER.fullmatch(token):
        raise ValueError("bearer token file must contain one valid token")
    return token.decode("ascii")


def reserve_quota(path, size, records, byte_limit, event_limit, pilot=None):
    with closing(sqlite3.connect(path, timeout=5)) as conn, conn:
        conn.execute("BEGIN IMMEDIATE")
        conn.execute("""
            CREATE TABLE IF NOT EXISTS daily_usage (
                utc_day TEXT PRIMARY KEY,
                reserved_bytes INTEGER NOT NULL CHECK (reserved_bytes >= 0),
                reserved_records INTEGER NOT NULL CHECK (reserved_records >= 0)
            )
        """)
        instant = datetime.now(timezone.utc)
        today = instant.date().isoformat()
        if pilot:
            if not pilot.allows(instant):
                return False
            used_by_pilot, = conn.execute(
                "SELECT COALESCE(SUM(reserved_records), 0) FROM daily_usage WHERE utc_day BETWEEN ? AND ?",
                (pilot.starts_at.date().isoformat(), today),
            ).fetchone()
            if not isinstance(used_by_pilot, int) or used_by_pilot < 0:
                raise sqlite3.DatabaseError("invalid pilot quota counters")
            if used_by_pilot + records > PILOT_DAILY_RECORD_LIMIT * PILOT_DAYS:
                return False
        usage = conn.execute(
            "SELECT reserved_bytes, reserved_records FROM daily_usage WHERE utc_day = ?", (today,)
        ).fetchone()
        used_bytes, used_records = usage or (0, 0)
        if not all(isinstance(value, int) and value >= 0 for value in (used_bytes, used_records)):
            raise sqlite3.DatabaseError("invalid daily quota counters")
        remaining_bytes = byte_limit - used_bytes
        remaining_records = event_limit - used_records
        if size > remaining_bytes or records > remaining_records:
            return False
        conn.execute("""
            INSERT INTO daily_usage (utc_day, reserved_bytes, reserved_records) VALUES (?, ?, ?)
            ON CONFLICT(utc_day) DO UPDATE SET
                reserved_bytes = excluded.reserved_bytes,
                reserved_records = excluded.reserved_records
        """, (today, used_bytes + size, used_records + records))
    return True


def send_once(connection, path, batch, headers, permit=None):
    try:
        try:
            connection.connect()
        except (OSError, http.client.HTTPException):
            return Attempt("connection_failed")
        if permit is not None and not permit():
            return Attempt("pilot_inactive")
        try:
            connection.request("POST", path, body=batch, headers=headers)
            response = connection.getresponse()
        except (OSError, http.client.HTTPException):
            return Attempt("ambiguous_delivery")
        try:
            status = response.status
            if status == 204:
                return Attempt("accepted", status)
            if status == 429:
                retry_after = tuple(response.headers.get_all("Retry-After", []))
                return Attempt("throttled", status, retry_after)
            if status == 408 or status >= 500 or 200 <= status < 300:
                return Attempt("ambiguous_delivery", status)
            return Attempt("rejected", status)
        finally:
            with suppress(OSError):
                response.close()
    finally:
        with suppress(OSError):
            connection.close()


def wait_time(retry_after, default_delay):
    if not retry_after:
        return default_delay
    if len(retry_after) != 1:
        return None
    retry_value = retry_after[0].strip()
    if re.fullmatch(r"[0-9]+", retry_value):
        seconds = retry_value.lstrip("0") or "0"
        if len(seconds) > len(str(MAX_RETRY_WAIT)):
            return None
        delay = int(seconds)
    else:
        try:
            retry_at = parsedate_to_datetime(retry_value)
        except (TypeError, ValueError, OverflowError):
            return None
        if retry_at.tzinfo is None:
            return None
        delay = (retry_at - datetime.now(timezone.utc)).total_seconds()
    delay = max(default_delay, delay)
    return delay if delay <= MAX_RETRY_WAIT else None


def export(args, address, batch, records, headers, pilot=None):
    connection_type = http.client.HTTPConnection if args.mock_api else http.client.HTTPSConnection
    path = f"/dataCollectionRules/{args.rule_id}/streams/{args.stream}?api-version=2023-01-01"
    permit = (lambda: active_pilot(args.pilot_approval_file, pilot)) if pilot else None
    for index in range(args.attempts):
        if permit is not None and not permit():
            return Attempt("pilot_inactive"), index
        if not reserve_quota(
            args.quota_db, len(batch), records, args.daily_byte_limit, args.daily_event_limit, pilot
        ):
            return Attempt("quota_exceeded"), index
        connection = connection_type(*address, timeout=args.timeout)
        result = send_once(connection, path, batch, headers, permit)
        attempts = index + 1
        if attempts == args.attempts or result.status not in ("connection_failed", "throttled"):
            return result, attempts
        delay = wait_time(result.retry_after, args.retry_delay)
        if delay is None:
            return result, attempts
        time.sleep(delay)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--endpoint", required=True)
    parser.add_argument("--rule-id", required=True)
    parser.add_argument("--stream", help="Use the matching default stream when omitted.")
    parser.add_argument("--environment", required=True, choices=ENVIRONMENTS)
    parser.add_argument("--quota-db", required=True)
    parser.add_argument("--daily-byte-limit", required=True, type=int)
    parser.add_argument("--daily-event-limit", required=True, type=int)
    parser.add_argument("--mock-api", action="store_true")
    parser.add_argument("--pilot-pair", action="store_true", help="Require one SSH success and one heartbeat.")
    event_ids = parser.add_mutually_exclusive_group()
    event_ids.add_argument(
        "--synthetic-event-id", action="store_true",
        help="Carry fixture UUIDs to the loopback mock API only.",
    )
    event_ids.add_argument(
        "--stable-event-id", action="store_true",
        help="Send the five-field payload to the versioned stream.",
    )
    parser.add_argument("--token-file")
    parser.add_argument("--pilot-approval-file", help="Approved window and DCR for live vps-pilot.")
    parser.add_argument("--attempts", default=3, type=int)
    parser.add_argument("--retry-delay", default=1.0, type=float)
    parser.add_argument("--timeout", default=10.0, type=float)
    args = parser.parse_args()
    if args.synthetic_event_id and not args.mock_api:
        parser.error("synthetic EventId is available only with --mock-api")
    if args.mock_api and args.environment != "homologation":
        parser.error("mock API accepts only homologation")
    live_pilot = not args.mock_api and args.environment == "vps-pilot"
    if live_pilot and (not args.pilot_approval_file or not args.stable_event_id):
        parser.error("live vps-pilot requires --pilot-approval-file and --stable-event-id")
    if args.pilot_approval_file and not live_pilot:
        parser.error("--pilot-approval-file is only for live vps-pilot")
    if live_pilot and args.daily_event_limit > PILOT_DAILY_RECORD_LIMIT:
        parser.error(f"vps-pilot cannot exceed {PILOT_DAILY_RECORD_LIMIT} records per UTC day")
    if not args.mock_api and not args.token_file:
        parser.error("live API requires a bearer token file")
    if args.stream is None:
        args.stream = STABLE_EVENT_STREAM if args.stable_event_id else DEFAULT_STREAM
    if (args.stable_event_id and args.stream != STABLE_EVENT_STREAM) or (
        not args.stable_event_id and args.stream.casefold() == STABLE_EVENT_STREAM.casefold()
    ):
        parser.error(f"--stable-event-id and stream {STABLE_EVENT_STREAM} must be used together")
    if not RULE_ID.fullmatch(args.rule_id) or not STREAM_NAME.fullmatch(args.stream):
        parser.error("invalid data collection rule ID or custom stream name")
    if not args.quota_db or args.quota_db == ":memory:" or args.quota_db.startswith("file:"):
        parser.error("quota database must be a persistent filesystem path")
    if not all(0 < value <= MAX_SQLITE_INTEGER for value in (args.daily_byte_limit, args.daily_event_limit)):
        parser.error("daily quota limits must be positive SQLite integers")
    if args.attempts < 1 or not (0 <= args.retry_delay <= MAX_RETRY_WAIT):
        parser.error("attempts must be positive and retry delay must be between 0 and 60 seconds")
    if not (0 < args.timeout <= MAX_TIMEOUT):
        parser.error(f"timeout must be positive and at most {MAX_TIMEOUT} seconds")
    try:
        address = endpoint_address(args.endpoint, args.mock_api)
        pilot = read_pilot_approval(args.pilot_approval_file) if live_pilot else None
        if pilot and (pilot.address != address or pilot.rule_id != args.rule_id):
            raise ValueError("pilot approval does not match the ingestion destination")
        if pilot and not pilot.allows(datetime.now(timezone.utc)):
            raise ValueError("pilot approval window is not active")
        batch, records = build_batch(
            sys.stdin.buffer, args.environment, synthetic_event_id=args.synthetic_event_id,
            stable_event_id=args.stable_event_id, pilot_pair=args.pilot_pair,
        )
        headers = {"Content-Type": "application/json"}
        if not args.mock_api:
            headers["Authorization"] = "Bearer " + read_bearer(args.token_file)
    except ValueError as exc:
        parser.error(str(exc))
    except OSError:
        parser.error("could not read sanitized input")
    try:
        result, attempts = export(args, address, batch, records, headers, pilot)
    except (sqlite3.Error, OSError):
        parser.error("could not reserve daily quota")
    output = {
        "status": result.status,
        "attempts": attempts,
        "records": records,
        "payload_bytes": len(batch),
    }
    if result.http_status is not None:
        output["http_status"] = result.http_status
    print(json.dumps(output))
    return 0 if result.status == "accepted" else 1


if __name__ == "__main__":
    sys.exit(main())

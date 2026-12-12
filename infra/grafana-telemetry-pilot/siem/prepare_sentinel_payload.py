"""Validates sanitized SSH NDJSON and emits one Azure Logs Ingestion API batch."""

import argparse
from datetime import datetime
import json
import re
import sys


JOB = "velar-ssh-journal"
ENVIRONMENTS = ("homologation", "vps-pilot", "production")
EVENTS = (
    "ssh_auth_failure", "ssh_auth_success", "collector_heartbeat",
    "sudo_command", "sudo_auth_failure", "sudo_denied",
    "fail2ban_ban", "fail2ban_unban",
    "http_4xx", "http_429", "http_5xx",
)
FIELDS = ("TimeGenerated", "Job", "Environment", "Event")
EVENT_ID_FIELDS = (*FIELDS, "EventId")
STABLE_EVENT_ID_PREFIX = "j1_"
STABLE_EVENT_ID = re.compile(STABLE_EVENT_ID_PREFIX + r"[0-9a-f]{64}")
SYNTHETIC_EVENT_ID = re.compile(
    r"[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}"
)
UTC_TIMESTAMP = re.compile(
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}"
    r"(?:\.[0-9]{1,6})?(?:Z|\+00:00)"
)
MAX_LINE_BYTES = 512
MAX_REQUEST_BYTES = 512 * 1024


def unique_object(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate field")
    return result


def encode_row(line, environment, *, synthetic_event_id=False, stable_event_id=False):
    try:
        row = json.loads(line.decode("utf-8"), object_pairs_hook=unique_object)
    except (UnicodeError, ValueError, RecursionError):
        raise ValueError("expected one UTF-8 JSON object with unique fields") from None

    fields = EVENT_ID_FIELDS if synthetic_event_id or stable_event_id else FIELDS
    if not isinstance(row, dict) or row.keys() != set(fields):
        if stable_event_id:
            raise ValueError("expected the four sanitized fields and a stable EventId")
        if synthetic_event_id:
            raise ValueError("expected the four sanitized fields and a synthetic EventId")
        raise ValueError("expected exactly the four sanitized fields")
    if any(not isinstance(value, str) for value in row.values()):
        raise ValueError("all fields must be strings")
    if row["Job"] != JOB or row["Environment"] != environment or row["Event"] not in EVENTS:
        raise ValueError("job, environment or event does not match the allowlist")
    if synthetic_event_id and not SYNTHETIC_EVENT_ID.fullmatch(row["EventId"]):
        raise ValueError("synthetic EventId must be a lowercase UUIDv4")
    if stable_event_id and not STABLE_EVENT_ID.fullmatch(row["EventId"]):
        raise ValueError("stable EventId must be j1_ followed by 64 lowercase hexadecimal digits")

    timestamp = row["TimeGenerated"]
    if not UTC_TIMESTAMP.fullmatch(timestamp):
        raise ValueError("TimeGenerated must be the source timestamp in UTC")
    timestamp = timestamp.removesuffix("Z").removesuffix("+00:00")
    try:
        datetime.fromisoformat(timestamp)
    except ValueError:
        raise ValueError("TimeGenerated is not a valid calendar timestamp") from None
    row["TimeGenerated"] = timestamp + "Z"
    sanitized = {field: row[field] for field in fields}
    return json.dumps(sanitized, separators=(",", ":")).encode("ascii")


def build_batch(source, environment, *, synthetic_event_id=False, stable_event_id=False, pilot_pair=False):
    if environment not in ENVIRONMENTS:
        raise ValueError("select a supported environment")
    if synthetic_event_id and environment != "homologation":
        raise ValueError("synthetic EventId requires homologation")
    if synthetic_event_id and stable_event_id:
        raise ValueError("choose only one EventId format")
    if pilot_pair and (environment != "vps-pilot" or not stable_event_id):
        raise ValueError("pilot pair requires vps-pilot and stable EventId")
    batch = bytearray(b"[")
    records = 0
    for line_number, line in enumerate(iter(lambda: source.readline(MAX_LINE_BYTES + 1), b""), 1):
        if len(line) > MAX_LINE_BYTES:
            raise ValueError(f"line {line_number}: exceeds the input record size limit")
        if not line.strip():
            continue
        try:
            row = encode_row(
                line, environment, synthetic_event_id=synthetic_event_id, stable_event_id=stable_event_id
            )
        except ValueError as exc:
            raise ValueError(f"line {line_number}: {exc}") from None
        if len(batch) + len(row) + bool(records) + 1 > MAX_REQUEST_BYTES:
            raise ValueError("request exceeds 512 KiB, split it into smaller batches")
        if records:
            batch.extend(b",")
        batch.extend(row)
        records += 1
    if not records:
        raise ValueError("batch is empty")
    batch.extend(b"]")
    if pilot_pair:
        rows = json.loads(batch)
        if records != 2 or {row["Event"] for row in rows} != {"ssh_auth_success", "collector_heartbeat"}:
            raise ValueError("pilot pair requires exactly one SSH success and one collector heartbeat")
        if rows[0]["EventId"] == rows[1]["EventId"]:
            raise ValueError("pilot pair requires distinct EventIds")
    return bytes(batch), records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--environment", required=True, choices=ENVIRONMENTS)
    parser.add_argument("--stable-event-id", action="store_true", help="Validate the five-field schema.")
    parser.add_argument("--pilot-pair", action="store_true", help="Require one SSH success and one heartbeat.")
    parser.add_argument("--validate-only", action="store_true", help="Print counts and byte size only.")
    args = parser.parse_args()
    try:
        batch, records = build_batch(
            sys.stdin.buffer, args.environment, stable_event_id=args.stable_event_id, pilot_pair=args.pilot_pair,
        )
    except ValueError as exc:
        parser.error(str(exc))
    if args.validate_only:
        print(json.dumps({"records": records, "payload_bytes": len(batch)}))
    else:
        sys.stdout.buffer.write(batch)


if __name__ == "__main__":
    main()

"""Sanitize a batch of journalctl JSON records for the VELAR SSH stream."""

import argparse
from datetime import datetime, timedelta, timezone
import hmac
import json
from pathlib import Path
import re
import sys

from prepare_sentinel_payload import (
    ENVIRONMENTS,
    JOB,
    MAX_REQUEST_BYTES,
    STABLE_EVENT_ID_PREFIX,
    unique_object,
)
from vps_sources import SUDO_IDENTIFIER, classify_sudo


SSH_UNITS = ("ssh.service", "sshd.service")
HEARTBEAT_UNIT = "velar-ssh-heartbeat.service"
AUTH_MESSAGE = re.compile(r"(Failed|Accepted) (?:publickey|password|keyboard-interactive/pam) for [^\r\n]+")
AUTH_EVENT = {"Failed": "ssh_auth_failure", "Accepted": "ssh_auth_success"}
MACHINE_ID = re.compile(r"[0-9a-f]{32}")
CURSOR = re.compile(r"[!-~]{1,1024}")
SOURCE_TIMESTAMP = re.compile(r"[0-9]{1,18}")
KEY_HEX = re.compile(rb"[0-9a-fA-F]{64}(?:\r?\n)?")
EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)
MAX_JOURNAL_LINE_BYTES = 64 * 1024


def read_key(path):
    try:
        with Path(path).open("rb") as source:
            content = source.read(67)
    except OSError:
        raise ValueError("could not read the EventId key file") from None
    if not KEY_HEX.fullmatch(content):
        raise ValueError("EventId key file must contain 32 bytes encoded as hexadecimal")
    key = bytes.fromhex(content.decode("ascii"))
    if len(set(key)) == 1:
        # Placeholders such as 00…00 make the opaque EventIds predictable.
        raise ValueError("EventId key looks like a placeholder; generate it with `openssl rand -hex 32`")
    return key


def sanitize_record(record, environment, key):
    if not isinstance(record, dict):
        raise ValueError("expected a journal JSON object")
    unit = record.get("_SYSTEMD_UNIT")
    message = record.get("MESSAGE")
    if not isinstance(message, str):
        return None
    if unit in SSH_UNITS:
        match = AUTH_MESSAGE.fullmatch(message)
        if match is None:
            return None
        event = AUTH_EVENT[match[1]]
    elif unit == HEARTBEAT_UNIT and message == "event=collector_heartbeat":
        event = "collector_heartbeat"
    elif (unit != HEARTBEAT_UNIT and record.get("SYSLOG_IDENTIFIER") == SUDO_IDENTIFIER
          # SYSLOG_IDENTIFIER is chosen by the sender (`logger -t sudo`). The trusted fields,
          # set by journald, prove the line came from the setuid sudo binary.
          and record.get("_UID") == "0" and record.get("_COMM") == SUDO_IDENTIFIER):
        event = classify_sudo(message)
        if event is None:
            return None
    else:
        return None

    machine = record.get("_MACHINE_ID")
    cursor = record.get("__CURSOR")
    raw_time = record.get("__REALTIME_TIMESTAMP")
    if not isinstance(machine, str) or not MACHINE_ID.fullmatch(machine) or machine == "0" * 32:
        raise ValueError("recognized event requires a valid journal machine ID")
    if not isinstance(cursor, str) or not CURSOR.fullmatch(cursor):
        raise ValueError("recognized event requires a valid journal cursor")
    if not isinstance(raw_time, str) or not SOURCE_TIMESTAMP.fullmatch(raw_time):
        raise ValueError("recognized event requires a valid journal timestamp")
    try:
        source_time = EPOCH + timedelta(microseconds=int(raw_time))
    except OverflowError:
        raise ValueError("journal timestamp is out of range") from None

    identity = f"velar-ssh-journal/v1\0{machine}\0{cursor}".encode("ascii")
    event_id = STABLE_EVENT_ID_PREFIX + hmac.digest(key, identity, "sha256").hex()
    return {
        "TimeGenerated": source_time.isoformat().replace("+00:00", "Z"),
        "Job": JOB,
        "Environment": environment,
        "Event": event,
        "EventId": event_id,
    }


def sanitize_batch(source, environment, key):
    output = bytearray()
    for number, line in enumerate(iter(lambda: source.readline(MAX_JOURNAL_LINE_BYTES + 1), b""), 1):
        if len(line) > MAX_JOURNAL_LINE_BYTES:
            raise ValueError(f"journal line {number}: exceeds the input record size limit")
        if not line.strip():
            continue
        try:
            record = json.loads(line.decode("utf-8"), object_pairs_hook=unique_object)
        except (UnicodeError, ValueError, RecursionError):
            raise ValueError(f"journal line {number}: expected valid UTF-8 JSON with unique fields") from None
        try:
            row = sanitize_record(record, environment, key)
        except ValueError as exc:
            raise ValueError(f"journal line {number}: {exc}") from None
        if row is None:
            continue
        encoded = json.dumps(row, separators=(",", ":")).encode("ascii") + b"\n"
        # The JSON array adds one net byte after replacing NDJSON delimiters.
        if len(output) + len(encoded) + 1 > MAX_REQUEST_BYTES:
            raise ValueError("sanitized batch exceeds 512 KiB, split the source into smaller batches")
        output.extend(encoded)
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--environment", required=True, choices=ENVIRONMENTS)
    parser.add_argument("--event-id-key-file", required=True)
    args = parser.parse_args()
    try:
        key = read_key(args.event_id_key_file)
        output = sanitize_batch(sys.stdin.buffer, args.environment, key)
    except (ValueError, OSError) as exc:
        parser.error(str(exc) if isinstance(exc, ValueError) else "could not read journal input")
    sys.stdout.buffer.write(output)


if __name__ == "__main__":
    main()

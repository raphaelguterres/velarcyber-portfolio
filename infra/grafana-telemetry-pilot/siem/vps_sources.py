"""Sanitize non-SSH VELAR VPS signals: sudo from the journal, Fail2ban and Caddy from files.

Only the event class and the source time leave the host. Users, commands, IP addresses,
paths, jails and request fields stay local.
"""

from dataclasses import dataclass
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import re
from typing import Callable


SUDO_IDENTIFIER = "sudo"
SUDO_COMMAND = re.compile(r"\S+ : (?:TTY=\S+ ; )?PWD=[^;]* ; USER=\S+ ; (?:ENV=[^;]* ; )?COMMAND=.+")
SUDO_DENIED = re.compile(r"\S+ : (?:command not allowed|user NOT in sudoers|a password is required) ; .+")
SUDO_AUTH_FAILURE = re.compile(r"pam_unix\(sudo:auth\): authentication failure;.*")

FAIL2BAN_LINE = re.compile(
    rb"([0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}:[0-9]{2}),([0-9]{3}) fail2ban\.actions +"
    rb"\[[0-9]+\]: NOTICE +\[[A-Za-z0-9_.-]{1,64}\] (Ban|Unban) \S+\r?\n?"
)
FAIL2BAN_EVENT = {b"Ban": "fail2ban_ban", b"Unban": "fail2ban_unban"}
CADDY_ACCESS_LOGGER = "http.log.access"

MAX_FILE_LINE_BYTES = 16 * 1024
FILE_SOURCES_PATHS = {
    "fail2ban": Path("/var/log/fail2ban.log"),
    "caddy-access": Path("/var/log/velar-security/access.jsonl"),
}


def classify_sudo(message):
    """Map one sudo journal message to an event name, or None when it carries no signal."""
    if not isinstance(message, str):
        return None
    if SUDO_AUTH_FAILURE.fullmatch(message):
        return "sudo_auth_failure"
    if SUDO_DENIED.fullmatch(message):
        return "sudo_denied"
    if SUDO_COMMAND.fullmatch(message):
        return "sudo_command"
    return None


def parse_caddy(line):
    """Return (source microseconds, event) for an access log error response, else None."""
    try:
        row = json.loads(line)
    except (UnicodeError, ValueError, RecursionError):
        return None
    if not isinstance(row, dict) or not str(row.get("logger", "")).startswith(CADDY_ACCESS_LOGGER):
        return None
    status, stamp = row.get("http_status"), row.get("ts")
    if isinstance(status, bool) or not isinstance(status, int) or not 100 <= status <= 599:
        return None
    if isinstance(stamp, bool) or not isinstance(stamp, (int, float)) or not math.isfinite(stamp) or stamp <= 0:
        return None
    if status < 400:
        return None
    event = "http_429" if status == 429 else "http_5xx" if status >= 500 else "http_4xx"
    return round(stamp * 1_000_000), event


def parse_fail2ban(line, tz=None):
    """Return (source microseconds, event) for a Fail2ban Ban or Unban action, else None.

    Fail2ban writes local wall-clock time; tz defaults to the host timezone.
    """
    match = FAIL2BAN_LINE.fullmatch(line)
    if match is None:
        return None
    try:
        local = datetime.strptime(match[1].decode("ascii"), "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return None
    local = local.replace(microsecond=int(match[2]) * 1000)
    moment = local.replace(tzinfo=tz) if tz is not None else local.astimezone()
    return int(moment.astimezone(timezone.utc).timestamp() * 1_000_000), FAIL2BAN_EVENT[match[3]]


@dataclass(frozen=True)
class FileSource:
    name: str
    path: Path
    parse: Callable


@dataclass(frozen=True)
class FileRead:
    status: str  # initialized, read, rotated or truncated
    inode: int
    offset: int
    lines: list
    skipped: int = 0


def default_file_sources():
    return (
        FileSource("fail2ban", FILE_SOURCES_PATHS["fail2ban"], parse_fail2ban),
        FileSource("caddy-access", FILE_SOURCES_PATHS["caddy-access"], parse_caddy),
    )


def _skip_oversized(source, offset):
    """Consume the rest of an oversized line. Returns the new offset, or None at EOF."""
    while True:
        chunk = source.readline(MAX_FILE_LINE_BYTES)
        if not chunk:
            return None
        offset += len(chunk)
        if chunk.endswith(b"\n"):
            return offset


def read_new_lines(path, inode, offset, limit):
    """Read complete lines appended since (inode, offset).

    The first call (inode None) starts at the end of the file. A new inode means the file
    was rotated and a shorter file means it was truncated; both restart at the beginning.
    A trailing line without a newline is left for the next call.
    """
    try:
        source = open(path, "rb")
    except FileNotFoundError:
        return None
    with source:
        info = os.fstat(source.fileno())
        if not os.path.isfile(path):
            raise OSError("log source is not a regular file")
        if inode is None:
            return FileRead("initialized", info.st_ino, info.st_size, [])
        status = "read"
        if info.st_ino != inode:
            status, offset = "rotated", 0
        elif info.st_size < offset:
            status, offset = "truncated", 0
        source.seek(offset)
        lines, skipped = [], 0
        while len(lines) < limit:
            line = source.readline(MAX_FILE_LINE_BYTES + 1)
            if not line:
                break
            if len(line) > MAX_FILE_LINE_BYTES:
                after = _skip_oversized(source, offset + len(line)) if not line.endswith(b"\n") else None
                if after is None and not line.endswith(b"\n"):
                    break
                offset = after if after is not None else offset + len(line)
                skipped += 1
                continue
            if not line.endswith(b"\n"):
                break
            lines.append((offset, line))
            offset += len(line)
        return FileRead(status, info.st_ino, offset, lines, skipped)

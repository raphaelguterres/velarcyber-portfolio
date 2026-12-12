from configparser import ConfigParser
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import time
import unittest

import collect_sentinel_vps as collector
from prepare_sentinel_payload import EVENTS, build_batch
import vps_sources


BRT = timezone(timedelta(hours=-3))
SECRET_MARKERS = (b"192.0.2.", b"private-user", b"/etc/shadow", b"/api/lead", b"secret-path")


def caddy(status, ts=1765400000.25, logger="http.log.access.velar_access"):
    return (json.dumps({"level": "info", "ts": ts, "logger": logger, "msg": "handled request",
                        "http_status": status, "duration": 0.01, "size": 10}) + "\n").encode()


def fail2ban(action, when="2026-12-08 10:12:13,456", jail="sshd", ip="192.0.2.7"):
    return f"{when} fail2ban.actions        [812]: NOTICE  [{jail}] {action} {ip}\n".encode()


class SudoClassificationTests(unittest.TestCase):
    def test_sudo_messages_map_to_events_without_content(self):
        cases = {
            "private-user : TTY=pts/0 ; PWD=/home/private-user ; USER=root ; COMMAND=/usr/bin/cat /etc/shadow":
                "sudo_command",
            "private-user : PWD=/srv ; USER=root ; COMMAND=/usr/bin/true": "sudo_command",
            "pam_unix(sudo:auth): authentication failure; logname=private-user uid=1000 euid=0 tty=/dev/pts/0 "
            "ruser=private-user rhost=  user=private-user": "sudo_auth_failure",
            "private-user : a password is required ; PWD=/home/private-user ; USER=root ; COMMAND=/usr/bin/id":
                "sudo_denied",
            "private-user : command not allowed ; TTY=pts/0 ; PWD=/ ; USER=root ; COMMAND=/usr/bin/id":
                "sudo_denied",
            "private-user : user NOT in sudoers ; TTY=pts/0 ; PWD=/ ; USER=root ; COMMAND=/usr/bin/id":
                "sudo_denied",
            "pam_unix(sudo:session): session opened for user root(uid=0) by private-user(uid=1000)": None,
            "private-user : 3 incorrect password attempts ; TTY=pts/0 ; PWD=/ ; USER=root ; COMMAND=/usr/bin/id":
                None,
        }
        for message, expected in cases.items():
            with self.subTest(message=message[:40]):
                self.assertEqual(vps_sources.classify_sudo(message), expected)

    def test_sudo_journal_record_is_sanitized_with_stable_id(self):
        record = {
            "__CURSOR": "s=abc;i=1", "__REALTIME_TIMESTAMP": "1765400000000000",
            "_SYSTEMD_UNIT": "session-12.scope", "_MACHINE_ID": "1" * 32, "SYSLOG_IDENTIFIER": "sudo",
            "_UID": "0", "_COMM": "sudo",
            "MESSAGE": "private-user : TTY=pts/0 ; PWD=/ ; USER=root ; COMMAND=/usr/bin/cat /etc/shadow",
        }
        row = collector.sanitize_record(record, "vps-pilot", bytes(32))
        self.assertEqual(row["Event"], "sudo_command")
        self.assertEqual(row, collector.sanitize_record(dict(record), "vps-pilot", bytes(32)))
        encoded = json.dumps(row).encode()
        for marker in SECRET_MARKERS:
            self.assertNotIn(marker, encoded)

    def test_sudo_identifier_written_by_another_process_is_ignored(self):
        # Any local user can run `logger -t sudo ...`; only journald's trusted fields prove the sender.
        base = {
            "__CURSOR": "s=abc;i=3", "__REALTIME_TIMESTAMP": "1765400000000000",
            "_SYSTEMD_UNIT": "session-12.scope", "_MACHINE_ID": "1" * 32, "SYSLOG_IDENTIFIER": "sudo",
            "MESSAGE": "pam_unix(sudo:auth): authentication failure; logname=x uid=1000 euid=0 tty=/dev/pts/0 "
                       "ruser=x rhost=  user=x",
        }
        forged = (
            {"_UID": "1000", "_COMM": "logger"},
            {"_UID": "1000", "_COMM": "sudo"},
            {"_UID": "0", "_COMM": "logger"},
            {},
        )
        for trusted in forged:
            with self.subTest(trusted=trusted):
                self.assertIsNone(collector.sanitize_record({**base, **trusted}, "vps-pilot", bytes(32)))
        genuine = collector.sanitize_record({**base, "_UID": "0", "_COMM": "sudo"}, "vps-pilot", bytes(32))
        self.assertEqual(genuine["Event"], "sudo_auth_failure")

    def test_sudo_identifier_from_ssh_unit_still_requires_ssh_format(self):
        record = {
            "__CURSOR": "s=abc;i=2", "__REALTIME_TIMESTAMP": "1765400000000000",
            "_SYSTEMD_UNIT": "ssh.service", "_MACHINE_ID": "1" * 32, "SYSLOG_IDENTIFIER": "sshd",
            "MESSAGE": "private-user : TTY=pts/0 ; PWD=/ ; USER=root ; COMMAND=/usr/bin/id",
        }
        self.assertIsNone(collector.sanitize_record(record, "vps-pilot", bytes(32)))

    def test_journal_query_adds_sudo_as_an_alternative_match(self):
        command = collector.journal_command(["--lines=1"])
        fields = next(item for item in command if item.startswith("--output-fields="))
        self.assertEqual(set(fields.split("=", 1)[1].split(",")),
                         {"MESSAGE", "_SYSTEMD_UNIT", "_MACHINE_ID", "SYSLOG_IDENTIFIER", "_UID", "_COMM"})
        plus = command.index("+")
        self.assertEqual(command[plus + 1], "SYSLOG_IDENTIFIER=sudo")
        self.assertIn("_SYSTEMD_UNIT=ssh.service", command[:plus])
        self.assertIn(f"_SYSTEMD_UNIT={collector.HEARTBEAT_UNIT}", command[:plus])
        self.assertEqual(command[-1], "--lines=1")


class EventIdKeyTests(unittest.TestCase):
    def test_key_with_a_single_repeated_byte_is_rejected(self):
        from sanitize_ssh_journal import read_key

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory, "key")
            for weak in ("00" * 32, "42" * 32, "ff" * 32):
                with self.subTest(key=weak[:4]):
                    path.write_text(weak + "\n", encoding="ascii")
                    with self.assertRaises(ValueError):
                        read_key(path)
            path.write_text(bytes(range(32)).hex() + "\n", encoding="ascii")
            self.assertEqual(read_key(path), bytes(range(32)))


class LineParserTests(unittest.TestCase):
    def test_caddy_keeps_only_error_classes(self):
        self.assertIsNone(vps_sources.parse_caddy(caddy(200)))
        self.assertIsNone(vps_sources.parse_caddy(caddy(308)))
        self.assertEqual(vps_sources.parse_caddy(caddy(404)), (1765400000250000, "http_4xx"))
        self.assertEqual(vps_sources.parse_caddy(caddy(429))[1], "http_429")
        self.assertEqual(vps_sources.parse_caddy(caddy(503))[1], "http_5xx")

    def test_caddy_rejects_foreign_or_malformed_lines(self):
        for line in (b"not json\n", caddy(404, logger="http.log.error"), caddy("404"), caddy(700),
                     caddy(404, ts="yesterday"), b'{"http_status": 404}\n', b"[]\n"):
            with self.subTest(line=line[:30]):
                self.assertIsNone(vps_sources.parse_caddy(line))

    def test_fail2ban_ban_and_unban_use_the_host_timezone(self):
        expected = int(datetime(2026, 12, 8, 13, 12, 13, 456000, timezone.utc).timestamp() * 1_000_000)
        self.assertEqual(vps_sources.parse_fail2ban(fail2ban("Ban"), BRT), (expected, "fail2ban_ban"))
        self.assertEqual(vps_sources.parse_fail2ban(fail2ban("Unban"), BRT)[1], "fail2ban_unban")

    def test_fail2ban_ignores_restore_found_and_garbage(self):
        for line in (fail2ban("Restore Ban"), fail2ban("Found"), b"garbage\n",
                     fail2ban("Ban", jail="bad jail"), fail2ban("Ban", when="2026-13-40 99:00:00,000")):
            with self.subTest(line=line[:60]):
                self.assertIsNone(vps_sources.parse_fail2ban(line, BRT))

    def test_new_events_pass_the_payload_allowlist(self):
        new = {"sudo_command", "sudo_auth_failure", "sudo_denied", "fail2ban_ban", "fail2ban_unban",
               "http_4xx", "http_429", "http_5xx"}
        self.assertLessEqual(new, set(EVENTS))
        line = json.dumps({"TimeGenerated": "2026-12-11T19:00:00Z", "Job": "velar-ssh-journal",
                           "Environment": "vps-pilot", "Event": "http_5xx", "EventId": "j1_" + "a" * 64})
        import io
        batch, records = build_batch(io.BytesIO(line.encode()), "vps-pilot", stable_event_id=True)
        self.assertEqual(records, 1)


class FileReaderTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.dir = Path(directory.name)
        self.path = self.dir / "access.jsonl"
        self.path.write_bytes(caddy(404))

    def append(self, data):
        with self.path.open("ab") as target:
            target.write(data)

    def test_first_read_starts_at_end_of_file(self):
        result = vps_sources.read_new_lines(self.path, None, 0, 10)
        self.assertEqual(result.status, "initialized")
        self.assertEqual(result.lines, [])
        self.assertEqual(result.offset, self.path.stat().st_size)

    def test_appended_complete_lines_are_read_and_partial_line_waits(self):
        start = vps_sources.read_new_lines(self.path, None, 0, 10)
        self.append(caddy(500) + b'{"partial":')
        result = vps_sources.read_new_lines(self.path, start.inode, start.offset, 10)
        self.assertEqual([line for _, line in result.lines], [caddy(500)])
        self.assertEqual(result.lines[0][0], start.offset)
        self.append(b"1}\n")
        again = vps_sources.read_new_lines(self.path, result.inode, result.offset, 10)
        self.assertEqual([line for _, line in again.lines], [b'{"partial":1}\n'])

    def test_rotation_and_truncation_restart_from_the_beginning(self):
        start = vps_sources.read_new_lines(self.path, None, 0, 10)
        replacement = self.dir / "new.jsonl"
        replacement.write_bytes(caddy(503))
        os.replace(replacement, self.path)
        rotated = vps_sources.read_new_lines(self.path, start.inode, start.offset, 10)
        self.assertEqual(rotated.status, "rotated")
        self.assertEqual([line for _, line in rotated.lines], [caddy(503)])
        self.path.write_bytes(b"")
        self.append(caddy(429))
        truncated = vps_sources.read_new_lines(self.path, rotated.inode, rotated.offset + 500, 10)
        self.assertEqual(truncated.status, "truncated")
        self.assertEqual([line for _, line in truncated.lines], [caddy(429)])

    def test_oversized_line_is_skipped_and_limit_is_respected(self):
        start = vps_sources.read_new_lines(self.path, None, 0, 10)
        self.append(b"x" * (vps_sources.MAX_FILE_LINE_BYTES + 10) + b"\n" + caddy(500) + caddy(501))
        result = vps_sources.read_new_lines(self.path, start.inode, start.offset, 1)
        self.assertEqual(result.skipped, 1)
        self.assertEqual([line for _, line in result.lines], [caddy(500)])
        rest = vps_sources.read_new_lines(self.path, result.inode, result.offset, 10)
        self.assertEqual([line for _, line in rest.lines], [caddy(501)])

    def test_missing_file_returns_none(self):
        self.assertIsNone(vps_sources.read_new_lines(self.dir / "absent.log", None, 0, 10))


class FileCollectionTests(unittest.TestCase):
    machine = "1" * 32
    key = bytes(range(32))

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.dir = Path(directory.name)
        self.db = sqlite3.connect(self.dir / "state.sqlite3")
        self.addCleanup(self.db.close)
        collector.setup(self.db)
        self.metrics = collector.new_metrics()
        self.access = self.dir / "access.jsonl"
        self.f2b = self.dir / "fail2ban.log"
        self.access.write_bytes(caddy(404))
        self.f2b.write_bytes(fail2ban("Ban"))
        self.sources = (
            vps_sources.FileSource("caddy-access", self.access, vps_sources.parse_caddy),
            vps_sources.FileSource("fail2ban", self.f2b, lambda line: vps_sources.parse_fail2ban(line, BRT)),
        )

    def collect(self, now):
        collector.collect_files(self.db, self.machine, self.key, now, self.metrics, self.sources)

    def outbox(self):
        return [json.loads(row[0]) for row in self.db.execute("SELECT payload FROM outbox ORDER BY sequence")]

    def test_files_start_at_tail_then_queue_only_sanitized_signals(self):
        now = int(time.time())
        self.collect(now)
        self.assertEqual(self.outbox(), [])
        self.assertEqual(self.metrics["initialized"], 1)
        with self.access.open("ab") as target:
            target.write(caddy(200, ts=now) + caddy(502, ts=now) + caddy(429, ts=now))
        when = datetime.fromtimestamp(now, BRT).strftime("%Y-%m-%d %H:%M:%S,000")
        with self.f2b.open("ab") as target:
            target.write(fail2ban("Ban", when=when) + fail2ban("Restore Ban", when=when))
        self.collect(now)
        events = self.outbox()
        self.assertEqual(sorted(event["Event"] for event in events), ["fail2ban_ban", "http_429", "http_5xx"])
        self.assertTrue(all(event["EventId"].startswith("j1_") for event in events))
        self.assertEqual(len({event["EventId"] for event in events}), 3)
        raw = b"".join(row[0] for row in self.db.execute("SELECT payload FROM outbox"))
        for marker in SECRET_MARKERS:
            self.assertNotIn(marker, raw)

    def test_rerun_without_new_lines_queues_nothing(self):
        now = int(time.time())
        self.collect(now)
        with self.access.open("ab") as target:
            target.write(caddy(500, ts=now))
        self.collect(now)
        self.collect(now)
        self.assertEqual(len(self.outbox()), 1)

    def test_http_signals_have_a_daily_cap(self):
        now = int(time.time())
        self.collect(now)
        with self.access.open("ab") as target:
            target.write(caddy(404, ts=now) * (collector.HTTP_EVENTS_PER_DAY + 5))
        while True:
            before = self.metrics["queued"]
            self.collect(now)
            if self.metrics["queued"] == before:
                break
        self.assertEqual(len(self.outbox()), collector.HTTP_EVENTS_PER_DAY)
        self.assertEqual(self.metrics["http_capped"], 5)

    def test_unreadable_source_is_reported_without_stopping_others(self):
        now = int(time.time())
        self.collect(now)
        broken = vps_sources.FileSource("broken", self.dir, vps_sources.parse_caddy)
        with self.access.open("ab") as target:
            target.write(caddy(500, ts=now))
        collector.collect_files(self.db, self.machine, self.key, now, self.metrics, (broken, *self.sources))
        self.assertEqual(self.metrics["source_error"], 1)
        self.assertEqual([event["Event"] for event in self.outbox()], ["http_5xx"])

    def test_missing_source_is_reported_without_stopping_others(self):
        now = int(time.time())
        self.collect(now)
        missing = vps_sources.FileSource("fail2ban-moved", self.dir / "absent.log", vps_sources.parse_fail2ban)
        with self.access.open("ab") as target:
            target.write(caddy(500, ts=now))
        collector.collect_files(self.db, self.machine, self.key, now, self.metrics, (missing, *self.sources))
        self.assertEqual(self.metrics["source_missing"], 1)
        self.assertEqual([event["Event"] for event in self.outbox()], ["http_5xx"])

    def test_old_lines_after_rotation_are_dropped_by_age(self):
        now = int(time.time())
        self.collect(now)
        replacement = self.dir / "next.jsonl"
        replacement.write_bytes(caddy(500, ts=now - collector.MAX_AGE - 10))
        os.replace(replacement, self.access)
        self.collect(now)
        self.assertEqual(self.outbox(), [])
        self.assertEqual(self.metrics["file_rotated"], 1)


class QuotaAndTimerTests(unittest.TestCase):
    def test_minute_cadence_fits_heartbeats_and_signals_in_daily_quota(self):
        self.assertGreaterEqual(collector.DAILY_EVENTS, 24 * 60 + collector.SIGNAL_EVENTS_PER_DAY)
        self.assertLess(collector.HTTP_EVENTS_PER_DAY, collector.SIGNAL_EVENTS_PER_DAY)
        self.assertGreaterEqual(collector.DAILY_BYTES, collector.DAILY_EVENTS * 256)

    def test_timer_runs_every_minute(self):
        timer = ConfigParser(interpolation=None)
        timer.read(Path(__file__).with_name("velar-sentinel-vps.timer"), encoding="utf-8")
        self.assertEqual(timer["Timer"]["OnCalendar"], "minutely")
        service = ConfigParser(interpolation=None)
        service.read(Path(__file__).with_name("velar-sentinel-vps.service"), encoding="utf-8")
        self.assertEqual(service["Service"]["ProtectSystem"], "strict")


if __name__ == "__main__":
    unittest.main()

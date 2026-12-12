from configparser import ConfigParser
from contextlib import closing
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
import tempfile
import time
import unittest
from unittest.mock import patch

import collect_sentinel_vps as collector
from export_sentinel_events import Attempt, reserve_quota


class ContinuousCollectorTests(unittest.TestCase):
    machine = "1" * 32
    key = bytes(range(32))

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name, "state.sqlite3")
        self.db = sqlite3.connect(self.path)
        self.addCleanup(self.db.close)
        collector.setup(self.db)
        self.now = int(time.time())
        self.today = datetime.fromtimestamp(self.now, timezone.utc).date().isoformat()
        self.metrics = collector.new_metrics()

    def source(self, cursor, event="ssh_auth_success", *, machine=None):
        heartbeat = event == "collector_heartbeat"
        return {
            "__CURSOR": cursor,
            "__REALTIME_TIMESTAMP": str(self.now * 1_000_000),
            "_SYSTEMD_UNIT": collector.HEARTBEAT_UNIT if heartbeat else "ssh.service",
            "_MACHINE_ID": machine or self.machine,
            "MESSAGE": ("event=collector_heartbeat" if heartbeat
                        else "Accepted publickey for private-user from 192.0.2.9 port 45100 ssh2"),
        }

    def stage(self, *records):
        collector.stage_events(self.db, records, self.machine, self.key,
                               0, "initial", self.now, self.metrics)

    def test_inclusive_journal_cursor_is_verified_and_not_replayed(self):
        original = self.source("original")
        with self.db:
            collector.save_checkpoint(self.db, "original", self.now * 1_000_000)
        with patch.object(collector, "journal_rows", return_value=[original, self.source("next")]) as read:
            collector.collect(self.db, self.machine, self.key, self.now, self.metrics)
        read.assert_called_once_with(["--cursor=original"], collector.MAX_SCAN + 1)
        self.assertEqual(self.metrics["queued"], 1)
        self.assertEqual(self.db.execute("SELECT cursor FROM checkpoint").fetchone(), ("next",))
        payload = self.db.execute("SELECT payload FROM outbox").fetchone()[0]
        self.assertEqual(set(json.loads(payload)), {"TimeGenerated", "Job", "Environment", "Event", "EventId"})
        self.assertNotIn(b"private-user", payload)
        self.assertNotIn(b"192.0.2.9", payload)

    def test_tail_initialization_and_cursor_gap_do_not_upload_old_rows(self):
        with patch.object(collector, "journal_rows", return_value=[self.source("initial")]) as read:
            collector.collect(self.db, self.machine, self.key, self.now, self.metrics)
        read.assert_called_once_with(["--lines=1"], 2)
        self.assertEqual(self.metrics["initialized"], 1)
        with patch.object(collector, "journal_rows", side_effect=[[self.source("gap")], [self.source("tail")]]):
            collector.collect(self.db, self.machine, self.key, self.now, self.metrics)
        self.assertEqual(self.metrics["cursor_reset"], 1)
        self.assertEqual(self.db.execute("SELECT cursor FROM checkpoint").fetchone(), ("tail",))
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM outbox").fetchone(), (0,))

    def test_foreign_journal_record_rolls_back_staged_events_and_cursor(self):
        with self.db:
            collector.save_checkpoint(self.db, "initial", 0)
        with self.assertRaises(ValueError):
            self.stage(self.source("valid"), self.source("foreign", machine="2" * 32))
        self.assertEqual(self.db.execute("SELECT cursor FROM checkpoint").fetchone(), ("initial",))
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM outbox").fetchone(), (0,))

    def test_crash_or_ambiguous_delivery_never_requeues_the_same_ids(self):
        self.stage(self.source("login"), self.source("heartbeat", "collector_heartbeat"))
        items, count = collector.select_batch(self.db, self.now, self.today)
        collector.claim_batch(self.db, items, count, self.today)
        with closing(sqlite3.connect(self.path)) as reopened:
            collector.recover_queue(reopened, self.now, self.metrics)
            self.assertEqual(collector.select_batch(reopened, self.now, self.today), ([], 0))
        self.assertEqual(self.metrics["uncertain"], 2)

    def test_definite_throttle_requeues_both_records_only_after_retry_after(self):
        self.stage(self.source("login"), self.source("heartbeat", "collector_heartbeat"))
        items, count = collector.select_batch(self.db, self.now, self.today)
        collector.claim_batch(self.db, items, count, self.today)
        collector.finish_batch(self.db, items, Attempt("throttled", 429, ("300",)), self.now, self.metrics)
        self.assertEqual(self.metrics["retry_pending"], 2)
        self.assertEqual(collector.select_batch(self.db, self.now + 300, self.today), ([], 0))
        self.assertEqual(collector.select_batch(self.db, self.now + 301, self.today), (items, count))

    def test_retry_after_starts_when_delayed_throttle_response_finishes(self):
        self.stage(self.source("heartbeat", "collector_heartbeat"))
        config = collector.Config(
            "a", "b", "https://example.brazilsouth.ingest.monitor.azure.com", "dcr-" + "a" * 32,
            self.path, self.path, self.path, self.path,
        )
        response_at = self.now + 10
        with (patch.object(collector.time, "time", side_effect=(self.now, response_at)),
              patch.object(collector, "datetime", wraps=datetime) as clock,
              patch.object(collector, "access_token", return_value="sample"),
              patch.object(collector, "send_once", return_value=Attempt("throttled", 429, ("300",)))):
            clock.now.return_value = datetime.fromtimestamp(self.now, timezone.utc)
            collector.send_pending(self.db, config, self.metrics)

        self.assertEqual(self.metrics["retry_pending"], 1)
        self.assertEqual(collector.select_batch(self.db, self.now + 301, self.today), ([], 0))
        self.assertEqual(collector.select_batch(self.db, response_at + 300, self.today), ([], 0))
        batch, auth_count = collector.select_batch(self.db, response_at + 301, self.today)
        self.assertEqual((len(batch), auth_count), (1, 0))

    def test_quota_counts_newest_heartbeat_before_auth_and_bounds_each_attempt(self):
        self.stage(self.source("login"), self.source("older", "collector_heartbeat"),
                   self.source("newer", "collector_heartbeat"))
        self.assertTrue(reserve_quota(self.path, collector.DAILY_BYTES - 260, collector.DAILY_EVENTS - 1,
                                      collector.DAILY_BYTES, collector.DAILY_EVENTS))
        items, count = collector.select_batch(self.db, self.now, self.today)
        self.assertEqual(count, 0)
        self.assertEqual(len(items), 1)
        event = json.loads(items[0][1])
        self.assertEqual(event["EventId"], collector.sanitize_record(
            self.source("newer", "collector_heartbeat"), collector.ENVIRONMENT, self.key)["EventId"])
        payload_bytes = len(items[0][1]) + 2
        self.assertTrue(reserve_quota(self.path, payload_bytes, 1, collector.DAILY_BYTES, collector.DAILY_EVENTS))
        self.assertFalse(reserve_quota(self.path, 1, 1, collector.DAILY_BYTES, collector.DAILY_EVENTS))
        self.assertEqual(collector.select_batch(self.db, self.now, self.today), ([], 0))

    def failure(self, cursor):
        record = self.source(cursor)
        record["MESSAGE"] = "Failed password for private-user from 192.0.2.9 port 45100 ssh2"
        return record

    def queued_events(self, items):
        return [json.loads(payload)["Event"] for _, payload in items]

    def test_priority_signals_are_sent_before_older_noise(self):
        self.stage(*(self.failure(f"fail-{n}") for n in range(5)), self.source("login"))
        with self.db:
            self.db.execute("INSERT INTO auth_usage VALUES (?, ?)",
                            (self.today, collector.NOISE_EVENTS_PER_DAY - 1))
        items, count = collector.select_batch(self.db, self.now, self.today)
        self.assertEqual(count, 2)
        self.assertEqual(self.queued_events(items), ["ssh_auth_success", "ssh_auth_failure"])

    def test_noise_cannot_spend_the_reserve_kept_for_priority_signals(self):
        self.stage(*(self.failure(f"fail-{n}") for n in range(3)))
        with self.db:
            self.db.execute("INSERT INTO auth_usage VALUES (?, ?)", (self.today, collector.NOISE_EVENTS_PER_DAY))
        self.assertEqual(collector.select_batch(self.db, self.now, self.today), ([], 0))
        self.stage(self.source("login"))
        items, count = collector.select_batch(self.db, self.now, self.today)
        self.assertEqual((self.queued_events(items), count), (["ssh_auth_success"], 1))

    def test_full_outbox_evicts_noise_to_keep_a_priority_signal(self):
        stamp = self.now * 1_000_000
        size = 0
        with self.db:
            for n in range(collector.MAX_OUTBOX):
                size = collector.enqueue(self.db, {"EventId": f"j1_noise{n}", "Event": "http_4xx"},
                                         stamp, self.now, size, self.metrics)
            noise = collector.enqueue(self.db, {"EventId": "j1_more", "Event": "http_4xx"},
                                      stamp, self.now, size, self.metrics)
            kept = collector.enqueue(self.db, {"EventId": "j1_login", "Event": "ssh_auth_success"},
                                     stamp, self.now, size, self.metrics)
        self.assertEqual((noise, kept), (collector.MAX_OUTBOX, collector.MAX_OUTBOX))
        events = dict(self.db.execute("SELECT event_id, event_type FROM outbox"))
        self.assertNotIn("j1_more", events)
        self.assertEqual(events["j1_login"], "ssh_auth_success")
        self.assertNotIn("j1_noise0", events)
        self.assertEqual(len(events), collector.MAX_OUTBOX)

    def test_bearer_exists_only_in_transport_headers(self):
        self.stage(self.source("login"), self.source("heartbeat", "collector_heartbeat"))
        config = collector.Config(
            "a", "b", "https://example.brazilsouth.ingest.monitor.azure.com", "dcr-" + "a" * 32,
            self.path, self.path, self.path, self.path,
        )
        bearer = "sampleBearerNeverStored"
        with patch.object(collector, "access_token", return_value=bearer), \
                patch.object(collector, "send_once", return_value=Attempt("accepted", 204)) as send:
            collector.send_pending(self.db, config, self.metrics)
        self.assertEqual(self.metrics["sent"], 2)
        _, _, body, headers = send.call_args.args
        self.assertEqual(headers["Authorization"], f"Bearer {bearer}")
        self.assertNotIn(bearer.encode(), body)
        self.assertNotIn(bearer.encode(), self.path.read_bytes())
        self.assertNotIn(bearer, json.dumps(self.metrics))


class HeartbeatUnitTests(unittest.TestCase):
    def test_heartbeat_checks_for_any_active_ssh_service_or_socket(self):
        unit = Path(__file__).resolve().parents[1] / "velar-ssh-heartbeat.service"
        config = ConfigParser(interpolation=None)
        config.read(unit, encoding="utf-8")

        self.assertFalse({"requisite", "requires", "wants", "bindsto"} & set(config["Unit"]))
        command = config["Service"]["ExecCondition"].split()
        self.assertEqual(command[:3], ["/usr/bin/systemctl", "--quiet", "is-active"])
        self.assertCountEqual(command[3:], ["ssh.service", "sshd.service", "ssh.socket", "sshd.socket"])


if __name__ == "__main__":
    unittest.main()

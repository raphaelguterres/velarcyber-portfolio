"""Check the cost approval and send controls without an Azure connection."""

from contextlib import closing
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

import export_sentinel_events as exporter
from render_sentinel_scheduled_rule import render_rule


MODULE = Path(__file__).with_name("export_sentinel_events.py")
ENDPOINT = "https://example.brasilsouth.ingest.monitor.azure.com"
RULE = "dcr-" + "0" * 32


class PilotTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.approval_file = Path(tmp.name) / "approval.json"
        self.quota = Path(tmp.name) / "quota.sqlite"
        self.now = datetime.now(timezone.utc)
        self.start = self.now - timedelta(minutes=1)
        self.end = self.start + timedelta(days=14)
        self.write_approval()

    def write_approval(self, **overrides):
        fields = {
            "endpoint": ENDPOINT, "rule_id": RULE,
            "starts_at": self.start.isoformat(), "ends_at": self.end.isoformat(),
        }
        fields.update(overrides)
        self.approval_file.write_text(json.dumps(fields), encoding="utf-8")

    def live_cli(self, *args):
        return subprocess.run(
            [sys.executable, "-B", str(MODULE), "--endpoint", ENDPOINT, "--rule-id", RULE,
             "--environment", "vps-pilot", "--stable-event-id", "--token-file", "file-not-read",
             "--quota-db", str(self.quota), "--daily-byte-limit", "2048000", *args],
            input=b"", capture_output=True, timeout=10,
        )

    def test_live_pilot_requires_explicit_approval_before_quota(self):
        result = self.live_cli("--daily-event-limit", "2000")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b"requires --pilot-approval-file", result.stderr)
        self.assertFalse(self.quota.exists())

    def test_live_pilot_rejects_over_limit_and_wrong_destination(self):
        options = ("--pilot-approval-file", str(self.approval_file))
        result = self.live_cli(*options, "--daily-event-limit", "2001")
        self.assertIn(b"cannot exceed 2000", result.stderr)
        self.write_approval(rule_id="dcr-" + "1" * 32)
        result = self.live_cli(*options, "--daily-event-limit", "2000")
        self.assertIn(b"does not match the ingestion destination", result.stderr)
        self.assertFalse(self.quota.exists())

    def test_approval_end_is_exclusive_and_duration_is_validated(self):
        approval = exporter.read_pilot_approval(self.approval_file)
        self.assertTrue(approval.allows(self.start))
        self.assertFalse(approval.allows(self.end))
        self.write_approval(ends_at=(self.end + timedelta(seconds=1)).isoformat())
        with self.assertRaises(ValueError):
            exporter.read_pilot_approval(self.approval_file)

    def test_expired_live_pilot_is_blocked_before_reading_token_or_quota(self):
        self.write_approval(ends_at=self.now.isoformat())
        result = self.live_cli("--pilot-approval-file", str(self.approval_file), "--daily-event-limit", "2000")
        self.assertIn(b"window is not active", result.stderr)
        self.assertFalse(self.quota.exists())

    def test_revoked_approval_blocks_post_even_after_connect(self):
        approval = exporter.read_pilot_approval(self.approval_file)
        self.approval_file.unlink()
        connection = Mock()
        permit = lambda: exporter.active_pilot(self.approval_file, approval)
        self.assertEqual(exporter.send_once(connection, "/mock", b"[]", {}, permit).status, "pilot_inactive")
        connection.connect.assert_called_once()
        connection.request.assert_not_called()

    def test_daily_quota_of_2000_is_persistent(self):
        approval = exporter.read_pilot_approval(self.approval_file)
        self.assertTrue(exporter.reserve_quota(self.quota, 100, 2000, 2048000, 2000, approval))
        self.assertFalse(exporter.reserve_quota(self.quota, 100, 1, 2048000, 2000, approval))

    def test_14_day_quota_does_not_allow_extra_partial_utc_day(self):
        sample_now = datetime(2026, 12, 8, 15, tzinfo=timezone.utc)
        start = sample_now - timedelta(days=14) + timedelta(minutes=1)
        self.write_approval(starts_at=start.isoformat(), ends_at=(start + timedelta(days=14)).isoformat())
        approval = exporter.read_pilot_approval(self.approval_file)
        with patch.object(exporter, "datetime", wraps=datetime) as clock:
            clock.now.return_value = sample_now
            self.assertTrue(exporter.reserve_quota(self.quota, 1, 1, 2048000, 2000, approval))
            with closing(sqlite3.connect(self.quota)) as connection, connection:
                for day in range(14):
                    date = (start + timedelta(days=day)).date()
                    connection.execute(
                        "INSERT INTO daily_usage VALUES (?, ?, ?)",
                        (date.isoformat(), 100, 2000 if day else 1998),
                    )
            self.assertTrue(exporter.reserve_quota(self.quota, 1, 1, 2048000, 2000, approval))
            self.assertFalse(exporter.reserve_quota(self.quota, 1, 1, 2048000, 2000, approval))

    def test_pilot_rules_render_disabled_and_match_dcr_environment(self):
        dcr = json.loads(MODULE.with_name("sentinel-dcr-vps-pilot.template.json").read_text(encoding="utf-8"))
        transform = dcr["properties"]["dataFlows"][0]["transformKql"]
        self.assertIn('Environment == "vps-pilot"', transform)
        for kind in ("burst", "collector-gap"):
            with self.subTest(kind=kind):
                draft = render_rule(kind, "vps-pilot")["properties"]
                self.assertIn('Environment == "vps-pilot"', draft["query"])
                self.assertNotIn('Environment == "homologation"', draft["query"])
                self.assertFalse(draft["enabled"])
                self.assertFalse(draft["incidentConfiguration"]["createIncident"])

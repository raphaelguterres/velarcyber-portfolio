import io
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

import prepare_sentinel_payload as payload


def ndjson(**overrides):
    row = {
        "TimeGenerated": "2026-12-06T19:00:00.123456+00:00",
        "Job": payload.JOB,
        "Environment": "production",
        "Event": "collector_heartbeat",
    }
    row.update(overrides)
    return json.dumps(row).encode("ascii") + b"\n"


class SentinelPayloadTests(unittest.TestCase):
    def test_well_formed_batch_keeps_exact_fields_and_source_time(self):
        batch, count = payload.build_batch(
            io.BytesIO(ndjson() + ndjson(Event="ssh_auth_success")), "production"
        )
        self.assertEqual(count, 2)
        records = json.loads(batch)
        self.assertEqual(list(records[0]), list(payload.FIELDS))
        self.assertEqual(records[0]["TimeGenerated"], "2026-12-06T19:00:00.123456Z")
        self.assertEqual(records[1]["Event"], "ssh_auth_success")

    def test_production_refuses_test_data(self):
        for environment in ("homologation", "vps-pilot"):
            with self.subTest(environment=environment), self.assertRaisesRegex(ValueError, "allowlist"):
                payload.build_batch(io.BytesIO(ndjson(Environment=environment)), "production")

    def test_stable_mode_requires_and_preserves_versioned_event_id(self):
        stable_id = "j1_" + "ab" * 32
        batch, count = payload.build_batch(io.BytesIO(ndjson(EventId=stable_id)), "production", stable_event_id=True)
        self.assertEqual(count, 1)
        self.assertEqual(json.loads(batch)[0]["EventId"], stable_id)
        invalid = (ndjson(), ndjson(EventId="372651b5-d912-469b-9aa8-84bd6a171228"), ndjson(EventId="j1_ABC"))
        for row in invalid:
            with self.subTest(row=row), self.assertRaisesRegex(ValueError, "stable EventId"):
                payload.build_batch(io.BytesIO(row), "production", stable_event_id=True)

    def test_pilot_pair_requires_exactly_one_of_each_event_with_distinct_ids(self):
        heartbeat = ndjson(Environment="vps-pilot", EventId="j1_" + "a" * 64)
        success = ndjson(Environment="vps-pilot", Event="ssh_auth_success", EventId="j1_" + "b" * 64)
        batch, count = payload.build_batch(
            io.BytesIO(heartbeat + success), "vps-pilot", stable_event_id=True, pilot_pair=True,
        )
        self.assertEqual(count, 2)
        self.assertEqual([row["Event"] for row in json.loads(batch)], ["collector_heartbeat", "ssh_auth_success"])

        failure = success.replace(b"ssh_auth_success", b"ssh_auth_failure")
        same_id = success.replace(b"b" * 64, b"a" * 64)
        for data, error in (
            (heartbeat, "exactly one"),
            (heartbeat + heartbeat, "exactly one"),
            (heartbeat + failure, "exactly one"),
            (heartbeat + success + heartbeat, "exactly one"),
            (heartbeat + same_id, "distinct EventIds"),
        ):
            with self.subTest(error=error, data=data), self.assertRaisesRegex(ValueError, error):
                payload.build_batch(io.BytesIO(data), "vps-pilot", stable_event_id=True, pilot_pair=True)

    def test_pilot_pair_requires_pilot_environment_and_versioned_event_id(self):
        for environment, stable in (("vps-pilot", False), ("production", True), ("homologation", True)):
            with self.subTest(environment=environment, stable=stable), self.assertRaisesRegex(ValueError, "requires"):
                payload.build_batch(io.BytesIO(), environment, stable_event_id=stable, pilot_pair=True)

    def test_raw_fields_and_message_strings_are_rejected_without_echo(self):
        marker = "nonpublic-value"
        for values in ({"ip": marker}, {"message": marker}, {"Event": marker}):
            with self.subTest(overrides=values), self.assertRaises(ValueError) as error:
                payload.build_batch(io.BytesIO(ndjson(**values)), "production")
            self.assertNotIn(marker, str(error.exception))

    def test_duplicate_field_and_invalid_or_non_utc_time(self):
        duplicated = ndjson().rstrip()[:-1] + b', "Event": "ssh_auth_failure"}\n'
        cases = (
            duplicated,
            ndjson(TimeGenerated="2026-02-31T18:00:00Z"),
            ndjson(TimeGenerated="2026-12-06T18:00:00-03:00"),
            ndjson(TimeGenerated="2026-12-06T18:00:00"),
        )
        for case in cases:
            with self.subTest(case=case), self.assertRaises(ValueError):
                payload.build_batch(io.BytesIO(case), "production")

    def test_bounds_include_json_overhead(self):
        row = ndjson()
        size = len(payload.build_batch(io.BytesIO(row), "production")[0])
        with patch.object(payload, "MAX_REQUEST_BYTES", size):
            self.assertEqual(len(payload.build_batch(io.BytesIO(row), "production")[0]), size)
            with self.assertRaisesRegex(ValueError, "split"):
                payload.build_batch(io.BytesIO(row * 2), "production")
        with self.assertRaisesRegex(ValueError, "record size"):
            payload.build_batch(io.BytesIO(b" " * (payload.MAX_LINE_BYTES + 1)), "production")
        with self.assertRaisesRegex(ValueError, "empty"):
            payload.build_batch(io.BytesIO(b"\n"), "production")

    def test_cli_never_emits_a_partial_batch(self):
        result = subprocess.run(
            [sys.executable, "-B", str(Path(payload.__file__)), "--environment", "production"],
            input=ndjson() + ndjson(Environment="homologation"),
            capture_output=True,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, b"")
        self.assertIn(b"line 2", result.stderr)


if __name__ == "__main__":
    unittest.main()

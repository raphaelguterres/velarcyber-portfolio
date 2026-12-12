"""Synthetic journal to loopback ingestion, declared schema and local KQL."""

from datetime import timezone
from http.server import HTTPServer
from importlib.util import find_spec
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from threading import Thread
import unittest

import test_export_sentinel_events as http_fixture
import test_ssh_scheduled_burst as kql_fixture


DIRECTORY = Path(__file__).parent
MACHINE_ID = "1234567890abcdef1234567890abcdef"
FIXTURE_MESSAGE = "Failed password for fixture-user from 192.0.2.1 port 22 ssh2"
TABLE = "VelarSshSanitized_CL"
INPUT_STREAM = "Custom-VelarSshSanitizedV2"
OUTPUT_STREAM = f"Custom-{TABLE}"
HOMOLOGATION_DCR = "sentinel-dcr-homologation.template.json"
EXPECTED_COLUMNS = [
    ("TimeGenerated", "datetime"),
    ("Job", "string"),
    ("Environment", "string"),
    ("Event", "string"),
    ("EventId", "string"),
]


def journal_record(seconds, cursor, **overrides):
    return {
        "__CURSOR": cursor,
        "__REALTIME_TIMESTAMP": str(int(kql_fixture.at(seconds).timestamp()) * 1_000_000),
        "_MACHINE_ID": MACHINE_ID,
        "_SYSTEMD_UNIT": "ssh.service",
        "MESSAGE": FIXTURE_MESSAGE,
    } | overrides


def ndjson(records):
    return b"".join(json.dumps(record).encode("ascii") + b"\n" for record in records)


def run_cli(script, data, *arguments):
    return subprocess.run(
        [sys.executable, "-B", str(DIRECTORY / script), *arguments],
        input=data,
        capture_output=True,
        timeout=10,
    )


def read_json(name):
    return json.loads((DIRECTORY / name).read_text(encoding="utf-8"))


class SentinelEventIdPipelineTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.path = Path(scratch.name)
        self.key = self.path / "key"
        self.key.write_bytes(bytes(range(32)).hex().encode() + b"\n")

    def origin(self, *records, key=None):
        return run_cli(
            "sanitize_ssh_journal.py", ndjson(records),
            "--environment", "homologation", "--event-id-key-file", str(key or self.key),
        )

    def sanitized(self, *records, key=None):
        result = self.origin(*records, key=key)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def test_stable_id_survives_process_restart_and_is_scoped_to_source_and_key(self):
        first = journal_record(100, "s=fixture;i=one")
        same_time = journal_record(100, "s=fixture;i=two")
        other_host = first | {"_MACHINE_ID": "abcdef1234567890abcdef1234567890"}
        other_key = self.path / "other-key"
        other_key.write_bytes(bytes(range(32, 64)).hex().encode())

        first_run = self.sanitized(first, same_time, other_host)
        second_run = self.sanitized(first)
        self.assertEqual(first_run.splitlines()[0], second_run.splitlines()[0])
        rows = [json.loads(line) for line in first_run.splitlines()]
        self.assertEqual(len({row["EventId"] for row in rows}), 3)
        self.assertEqual(len({row["TimeGenerated"] for row in rows}), 1)
        self.assertNotEqual(json.loads(self.sanitized(first, key=other_key))["EventId"], rows[0]["EventId"])
        for row in rows:
            self.assertEqual(row.keys(), {name for name, _ in EXPECTED_COLUMNS})
            self.assertRegex(row["EventId"], r"^j1_[0-9a-f]{64}$")
        for private in (MACHINE_ID, "s=fixture;i=one", "fixture-user", "192.0.2.1"):
            self.assertNotIn(private.encode("ascii"), first_run)

    def test_origin_rejects_malformed_identity_and_timestamp(self):
        valid = journal_record(90, "s=fixture;i=zero")
        for field, invalid in (
            ("_MACHINE_ID", "private-invalid-host"),
            ("__CURSOR", "private-invalid\ncursor"),
            ("__REALTIME_TIMESTAMP", "private-invalid-time"),
        ):
            with self.subTest(field=field):
                record = journal_record(100, "s=fixture;i=one", **{field: invalid})
                result = self.origin(valid, record)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, b"")
                self.assertNotIn(b"private-invalid", result.stderr)

    def test_declared_stream_and_table_share_the_versioned_schema(self):
        table = read_json("sentinel-table.schema.json")["properties"]["schema"]
        self.assertEqual(table["name"], TABLE)
        self.assertEqual(self.columns(table["columns"]), EXPECTED_COLUMNS)

        dcr = read_json(HOMOLOGATION_DCR)["properties"]
        self.assertEqual(self.columns(dcr["streamDeclarations"][INPUT_STREAM]["columns"]), EXPECTED_COLUMNS)
        flow, = dcr["dataFlows"]
        self.assertEqual(flow["streams"], [INPUT_STREAM])
        self.assertEqual(flow["outputStream"], OUTPUT_STREAM)

    @staticmethod
    def columns(columns):
        return [(column["name"], column["type"].lower()) for column in columns]

    def delivery(self, port, data):
        result = run_cli(
            "export_sentinel_events.py", data,
            "--endpoint", f"http://127.0.0.1:{port}", "--rule-id", http_fixture.RULE_ID,
            "--environment", "homologation", "--mock-api", "--stable-event-id",
            "--quota-db", str(self.path / "quota.sqlite3"), "--daily-byte-limit", "65536",
            "--daily-event-limit", "100", "--retry-delay", "0", "--timeout", "1",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        summary = json.loads(result.stdout)
        self.assertEqual(summary["status"], "accepted")
        return summary["attempts"]

    @unittest.skipUnless(find_spec("duckdb") and find_spec("duckdb_kql"), "DuckDB KQL opcional ausente")
    def test_loopback_retry_and_replay_preserve_ids_through_schema_and_kql(self):
        import duckdb

        first = journal_record(280, "s=fixture;i=one")
        second = journal_record(280, "s=fixture;i=two")
        third = journal_record(301, "s=fixture;i=three")
        with HTTPServer(("127.0.0.1", 0), http_fixture.MockIngestionHandler) as server:
            server.responses = [429, 204, 204, 204, 204]
            server.requests = []
            server.retry_after = "0"
            worker = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)
            worker.start()
            try:
                self.assertEqual(self.delivery(server.server_port, self.sanitized(first, second)), 2)
                self.assertEqual(self.delivery(server.server_port, self.sanitized(first)), 1)
                self.assertEqual(self.delivery(server.server_port, self.sanitized(third)), 1)
                self.assertEqual(self.delivery(server.server_port, self.sanitized(third)), 1)
            finally:
                server.shutdown()
                worker.join(timeout=2)

        self.assertFalse(server.responses)
        self.assertEqual(len(server.requests), 5)
        expect_path = f"/dataCollectionRules/{http_fixture.RULE_ID}/streams/{INPUT_STREAM}?api-version=2023-01-01"
        for path, headers, _ in server.requests:
            self.assertEqual(path, expect_path)
            self.assertNotIn("authorization", {name.lower() for name in headers})
        rejected, accepted, replay, new, late_replay = (request[2] for request in server.requests)
        self.assertEqual(rejected, accepted)
        self.assertEqual(json.loads(accepted)[0], json.loads(replay)[0])
        self.assertEqual(new, late_replay)

        with duckdb.connect(":memory:") as connection:
            events = self.apply_schema(connection, accepted, arrival=281)
            events.extend(self.apply_schema(connection, replay, arrival=401))
            self.assertEqual(self.evaluate(connection, 600, events), [])
            events.extend(self.apply_schema(connection, new, arrival=601))
            results = self.evaluate(connection, 900, events)
            self.assertEqual(len(results), 1)
            self.assertEqual((results[0]["Failures"], results[0]["PreviousFailures"]), (3, 2))
            events.extend(self.apply_schema(connection, late_replay, arrival=901))
            self.assertEqual(self.evaluate(connection, 1200, events), [])

    def apply_schema(self, connection, payload, *, arrival):
        import duckdb_kql

        records = json.loads(payload)
        dcr = read_json(HOMOLOGATION_DCR)["properties"]
        fields = self.columns(dcr["streamDeclarations"][INPUT_STREAM]["columns"])
        declared_columns = ", ".join(f"{name}:{kind}" for name, kind in fields)
        values = []
        for row in records:
            self.assertEqual(row.keys(), {name for name, _ in fields})
            values.extend(
                f"datetime({row[name]})" if kind == "datetime" else json.dumps(row[name])
                for name, kind in fields
            )
        query = f"let source = datatable({declared_columns}) [{', '.join(values)}];\n"
        query += dcr["dataFlows"][0]["transformKql"]
        result = duckdb_kql.query(connection, query, allow_write=False)
        rows = result.fetchall()
        self.assertEqual(list(result.columns), [name for name, _ in EXPECTED_COLUMNS])
        self.assertEqual(len(rows), len(records))
        events = []
        for generated, job, environment, event, event_id in rows:
            seconds = int((generated.replace(tzinfo=timezone.utc) - kql_fixture.BASE).total_seconds())
            events.append(kql_fixture.Event(seconds, arrival, event_id, job, environment, event))
        self.assertCountEqual([event.event_id for event in events], [row["EventId"] for row in records])
        return events

    @staticmethod
    def evaluate(connection, end, events):
        import duckdb_kql

        result = duckdb_kql.query(connection, kql_fixture.fixture_query(end, events), allow_write=False)
        return [dict(zip(result.columns, row, strict=True)) for row in result.fetchall()]


if __name__ == "__main__":
    unittest.main()

"""Testes locais opcionais da consulta agendada com relógio e ingestão fixos."""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from importlib.util import find_spec
import json
from pathlib import Path
import unittest


BASE = datetime(2026, 12, 7, tzinfo=timezone.utc)
QUERY_FILE = Path(__file__).with_name("ssh-scheduled-burst.kql")
JOB = "velar-ssh-journal"
ENVIRONMENT = "homologation"
SCHEMA = (
    "TimeGenerated:datetime, Job:string, Environment:string, Event:string, "
    "EventId:string, SyntheticArrivedAt:datetime"
)


@dataclass(frozen=True)
class Event:
    source: int
    arrival: int
    event_id: str
    job: str = JOB
    environment: str = ENVIRONMENT
    event: str = "ssh_auth_failure"


def at(seconds):
    return BASE + timedelta(seconds=seconds)


def kql_datetime(seconds):
    return f"datetime({at(seconds).isoformat().replace('+00:00', 'Z')})"


def fixture_query(evaluation_end, events):
    source = QUERY_FILE.read_text(encoding="utf-8")
    replacements = (
        ("let evaluationEnd = bin(now(), 5m);",
         f"let evaluationEnd = bin({kql_datetime(evaluation_end)}, 5m);"),
        ("| extend ArrivedAt = ingestion_time()", "| extend ArrivedAt = SyntheticArrivedAt"),
    )
    for dynamic, fixed in replacements:
        if source.count(dynamic) != 1:
            raise ValueError(f"Esperava uma única ocorrência da âncora {dynamic!r}.")
        source = source.replace(dynamic, fixed, 1)

    rows = []
    for record in events:
        labels = (record.job, record.environment, record.event, record.event_id)
        columns = [
            kql_datetime(record.source),
            *(json.dumps(value) for value in labels),
            kql_datetime(record.arrival),
        ]
        rows.append("  " + ", ".join(columns))
    data = f"let VelarSshSanitized_CL = datatable({SCHEMA}) [\n"
    return data + ",\n".join(rows) + "\n];\n" + source


@unittest.skipUnless(find_spec("duckdb") and find_spec("duckdb_kql"), "DuckDB KQL opcional ausente")
class ScheduledBurstKql(unittest.TestCase):
    def assert_window(self, evaluation_end, events, *, anchor=None, previous=None):
        import duckdb
        import duckdb_kql

        with duckdb.connect(":memory:") as connection:
            result = duckdb_kql.query(connection, fixture_query(evaluation_end, events), allow_write=False)
            rows = result.fetchall()
            if anchor is None:
                self.assertEqual(rows, [])
                return
            self.assertEqual(len(rows), 1, rows)
            row = dict(zip(result.columns, rows[0], strict=True))

        for column, expected in (("TimeGenerated", at(anchor)), ("WindowStart", at(anchor - 300))):
            timestamp = row[column]
            self.assertIsInstance(timestamp, datetime)
            if timestamp.tzinfo is None:
                timestamp = timestamp.replace(tzinfo=timezone.utc)
            self.assertEqual(timestamp, expected)
        self.assertEqual((row["Failures"], row["PreviousFailures"]), (3, previous))

    def test_burst_crossing_arrival_bucket_fires_once(self):
        events = (Event(280, 281, "one"), Event(299, 299, "two"), Event(301, 302, "three"))
        self.assert_window(300, events)
        self.assert_window(600, events, anchor=301, previous=2)
        self.assert_window(900, events)

    def test_execution_delay_within_same_bucket_preserves_window(self):
        events = (Event(280, 281, "one"), Event(299, 299, "two"), Event(301, 600, "three"))
        self.assert_window(600, events)
        self.assert_window(625, events)
        self.assert_window(900, events, anchor=301, previous=2)

    def test_late_older_event_completes_a_window_anchored_by_a_newer_event(self):
        events = (Event(240, 650, "one"), Event(250, 251, "two"), Event(260, 261, "three"))
        self.assert_window(300, events)
        self.assert_window(600, events)
        self.assert_window(900, events, anchor=260, previous=2)
        self.assert_window(1200, events)

    def test_maximum_ingestion_delay_is_inclusive(self):
        timely = (Event(250, 251, "two"), Event(260, 261, "three"))
        self.assert_window(900, (*timely, Event(240, 840, "one")), anchor=260, previous=2)

    def test_excessive_ingestion_delay_does_not_fire(self):
        events = (Event(240, 841, "one"), Event(250, 251, "two"), Event(260, 261, "three"))
        self.assert_window(900, events)

    def test_duplicate_and_empty_event_id_cannot_make_a_false_third(self):
        events = (
            Event(100, 101, "one"),
            Event(100, 401, "one"),
            Event(110, 111, "two"),
            Event(105, 402, ""),
        )
        self.assert_window(300, events)
        self.assert_window(600, events)

    def test_distinct_ids_with_same_timestamp_count_and_replays_do_not_refire(self):
        events = (
            Event(290, 291, "one"),
            Event(300, 300, "two"),
            Event(300, 301, "three"),
            Event(300, 600, "two"),
            Event(300, 601, "three"),
        )
        self.assert_window(300, events)
        self.assert_window(600, events, anchor=300, previous=1)
        self.assert_window(900, events)

    def test_rolling_window_excludes_its_exact_lower_boundary(self):
        events = (
            Event(60, 61, "one"),
            Event(61, 62, "two"),
            Event(360, 361, "three"),
            Event(359, 360, "other-job", job="another-collector"),
            Event(359, 360, "other-env", environment="vps-pilot"),
            Event(359, 360, "heartbeat", event="collector_heartbeat"),
        )
        self.assert_window(600, events)


if __name__ == "__main__":
    unittest.main()

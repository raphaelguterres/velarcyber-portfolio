"""Valida rascunhos de regras do Sentinel e seus resultados locais."""

from importlib.util import find_spec
import json
from pathlib import Path
import subprocess
import sys
import unittest

import render_sentinel_rule_fixture as live_fixtures
import ssh_kql_scenarios as fixtures


DIRECTORY = Path(__file__).parent
RENDERER = DIRECTORY / "render_sentinel_scheduled_rule.py"


class SentinelScheduledRuleDraftTests(unittest.TestCase):
    def render(self, rule, *options):
        result = subprocess.run(
            [sys.executable, "-B", str(RENDERER), "--rule", rule, *options],
            capture_output=True,
            timeout=10,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, b"")
        return json.loads(result.stdout)

    def test_both_drafts_are_disabled_and_group_one_alert_per_evaluation(self):
        for rule in ("burst", "collector-gap"):
            with self.subTest(rule=rule):
                draft = self.render(rule)
                self.assertEqual(draft["kind"], "Scheduled")
                properties = draft["properties"]
                for name, expected in (
                    ("queryFrequency", "PT5M"),
                    ("queryPeriod", "PT30M"),
                    ("triggerOperator", "GreaterThan"),
                    ("triggerThreshold", 0),
                ):
                    self.assertEqual(properties[name], expected, name)
                self.assertIs(properties["enabled"], False)
                self.assertIs(properties["suppressionEnabled"], False)
                self.assertIs(properties["incidentConfiguration"]["createIncident"], False)
                self.assertEqual(properties["eventGroupingSettings"]["aggregationKind"], "SingleAlert")
                self.assertFalse(properties.get("entityMappings"))
                self.assertFalse(properties.get("automationRules"))

    def test_drafts_use_the_versioned_kql_sources(self):
        burst = self.render("burst")["properties"]["query"]
        self.assertEqual(burst, (DIRECTORY / "ssh-scheduled-burst.kql").read_text(encoding="utf-8"))
        gap = self.render("collector-gap")["properties"]["query"]
        source = (DIRECTORY / "ssh-window.kql").read_text(encoding="utf-8")
        self.assertEqual(gap, source.rstrip() + "\n| where CollectorGap\n")

    def test_live_drafts_target_only_the_vps_feed(self):
        for rule in ("burst", "collector-gap"):
            with self.subTest(rule=rule):
                properties = self.render(rule, "--environment", "vps-pilot")["properties"]
                query = properties["query"]
                self.assertIn('Job == "velar-ssh-journal" and Environment == "vps-pilot"', query)
                self.assertNotIn('Environment == "homologation"', query)
                self.assertIn("isnotempty(EventId)", query)
                self.assertIn("project TimeGenerated =", query)
                self.assertTrue(properties["displayName"].startswith("VELAR VPS - "))
                self.assertEqual(properties["queryFrequency"], "PT5M")
                self.assertEqual(properties["queryPeriod"], "PT30M")
                self.assertFalse(properties["enabled"])
                self.assertFalse(properties["incidentConfiguration"]["createIncident"])
                self.assertEqual(properties["suppressionEnabled"], rule == "collector-gap")
                if rule == "collector-gap":
                    self.assertEqual(properties["suppressionDuration"], "PT30M")
                    self.assertIn("evaluationEnd - 15m", query)

    @unittest.skipUnless(find_spec("duckdb") and find_spec("duckdb_kql"), "DuckDB KQL opcional ausente")
    def test_collector_gap_filters_healthy_windows_even_with_an_ssh_burst(self):
        import duckdb
        import duckdb_kql

        alert_query = self.render("collector-gap")["properties"]["query"]
        self.assertEqual(alert_query.count(fixtures.CLOCK), 1)
        with duckdb.connect(":memory:") as connection:
            for name, expected_failures in (
                ("normal", None),
                ("disparo", None),
                ("perda-de-sinal", 0),
                ("coexistencia", 3),
                ("sinal-restaurado", None),
            ):
                with self.subTest(scenario=name):
                    table, separator, _ = fixtures.query_for(name).partition("\n];\n")
                    self.assertTrue(separator)
                    window_end = fixtures.timestamp(fixtures.SCENARIOS[name].seconds)
                    fixed_query = alert_query.replace(fixtures.CLOCK, f"let windowEnd = {window_end};", 1)
                    query = table + separator + fixed_query
                    result = duckdb_kql.query(connection, query, allow_write=False)
                    rows = result.fetchall()
                    if expected_failures is None:
                        self.assertEqual(rows, [])
                    else:
                        self.assertEqual(len(rows), 1, rows)
                        row = dict(zip(result.columns, rows[0], strict=True))
                        actual = (row["Failures"], row["Heartbeats"], row["CollectorGap"])
                        self.assertEqual(actual, (expected_failures, 0, True))

    @unittest.skipUnless(find_spec("duckdb") and find_spec("duckdb_kql"), "DuckDB KQL opcional ausente")
    def test_live_logic_fires_and_recovers_on_synthetic_data(self):
        import duckdb
        import duckdb_kql

        with duckdb.connect(":memory:") as connection:
            for case, (_, _, expected) in live_fixtures.CASES.items():
                with self.subTest(case=case):
                    query = live_fixtures.fixture_query(case)
                    result = duckdb_kql.query(connection, query, allow_write=False)
                    rows = result.fetchall()
                    self.assertEqual(len(rows), expected, rows)
                    if case == "ssh-disparo":
                        row = dict(zip(result.columns, rows[0], strict=True))
                        self.assertEqual((row["Failures"], row["PreviousFailures"]), (3, 2))
                    if case == "heartbeat-perda":
                        row = dict(zip(result.columns, rows[0], strict=True))
                        self.assertEqual(row["Heartbeats"], 0)


if __name__ == "__main__":
    unittest.main()

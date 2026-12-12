"""Testes da analise de snapshots do ensaio (sem rede, sem Docker, sem credenciais)."""

from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ensaio import analyze_snapshots, parse_restic_time  # noqa: E402

NOW = datetime(2026, 12, 13, 12, 0, tzinfo=timezone.utc)


def snap(moment, stamp=None, ident="a"):
    stamp = stamp or moment.strftime("%Y%m%dT%H%M%SZ")
    return {"id": ident * 64, "time": moment.isoformat(), "paths": [f"/var/backups/velar/{stamp}"]}


class AnalyzeSnapshots(unittest.TestCase):
    def test_daily_backups(self):
        snaps = [snap(NOW - timedelta(days=d, hours=8), ident=str(d % 10)) for d in range(0, 20)]
        result = analyze_snapshots(snaps, NOW)
        self.assertEqual(result["snapshots"], 20)
        self.assertEqual(result["idade_ultimo_h"], 8.0)
        self.assertEqual(result["maior_intervalo_14_dias_h"], 24.0)
        self.assertEqual(result["ultima_pasta"], (NOW - timedelta(hours=8)).strftime("%Y%m%dT%H%M%SZ"))

    def test_missed_day_shows_as_larger_gap(self):
        snaps = [snap(NOW - timedelta(days=d), ident=str(d)) for d in (1, 2, 4, 5)]
        self.assertEqual(analyze_snapshots(snaps, NOW)["maior_intervalo_14_dias_h"], 48.0)

    def test_order_does_not_matter(self):
        snaps = [snap(NOW - timedelta(days=d), ident=str(d)) for d in (3, 1, 2)]
        result = analyze_snapshots(snaps, NOW)
        self.assertEqual(result["ultimo_id"], "1" * 64)

    def test_retention_counts_weeks_and_months(self):
        snaps = [snap(NOW - timedelta(days=d), ident=str(d % 10)) for d in (1, 9, 16, 40, 70)]
        result = analyze_snapshots(snaps, NOW)
        self.assertEqual(result["semanas_distintas"], 5)
        self.assertEqual(result["meses_distintos"], 3)

    def test_empty_repository_fails(self):
        with self.assertRaises(RuntimeError):
            analyze_snapshots([], NOW)

    def test_latest_without_dated_folder_fails_unless_stamp_given(self):
        latest = {"id": "f" * 64, "time": NOW.isoformat(), "paths": ["/var/backups/velar"]}
        with self.assertRaises(RuntimeError):
            analyze_snapshots([latest], NOW)
        self.assertEqual(analyze_snapshots([latest], NOW, "20261213T062216Z")["ultima_pasta"], "20261213T062216Z")

    def test_restic_nanoseconds(self):
        moment = parse_restic_time("2026-12-12T04:12:21.123456789-03:00")
        self.assertEqual(moment, datetime(2026, 12, 12, 7, 12, 21, 123456, tzinfo=timezone.utc))


if __name__ == "__main__":
    unittest.main()

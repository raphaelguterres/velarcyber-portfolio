"""Exercita o contrato do laboratório com eventos sintéticos."""

from collections import Counter
from datetime import datetime, timedelta, timezone
import unittest


NOW = datetime(2026, 12, 7, 0, 7, tzinfo=timezone.utc)
JOB = "velar-ssh-journal"
ENVIRONMENT = "homologation"
FAILURE = "ssh_auth_failure"
SUCCESS = "ssh_auth_success"
HEARTBEAT = "collector_heartbeat"


def sample(seconds_ago, event, *, job=JOB, environment=ENVIRONMENT):
    return (NOW - timedelta(seconds=seconds_ago), job, environment, event)


def evaluate(events):
    """Define o resultado esperado para as consultas candidatas."""
    if events is None:
        return {"query_error": True}

    window_start = NOW - timedelta(minutes=5)
    counts = Counter(
        event
        for timestamp, job, environment, event in events
        if window_start <= timestamp < NOW
        and job == JOB
        and environment == ENVIRONMENT
    )
    return {
        "failures": counts[FAILURE],
        "successes": counts[SUCCESS],
        "heartbeats": counts[HEARTBEAT],
        "burst": counts[FAILURE] >= 3,
        "collector_gap": counts[HEARTBEAT] == 0,
    }


class SshWindowContract(unittest.TestCase):
    def setUp(self):
        self.failures = [sample(age, FAILURE) for age in (24, 18, 12)]
        self.heartbeat = sample(8, HEARTBEAT)
        self.success = sample(10, SUCCESS)

    def test_three_failures_raise_a_burst_with_collection_healthy(self):
        result = evaluate([*self.failures, self.heartbeat])
        self.assertEqual(result["failures"], 3)
        self.assertTrue(result["burst"])
        self.assertFalse(result["collector_gap"])

    def test_two_failures_and_one_success_stay_below_threshold(self):
        result = evaluate([*self.failures[:2], self.success, self.heartbeat])
        self.assertEqual((result["failures"], result["successes"]), (2, 1))
        self.assertFalse(result["burst"])

    def test_burst_and_loss_of_collection_can_coexist(self):
        result = evaluate(self.failures)
        self.assertTrue(result["burst"])
        self.assertTrue(result["collector_gap"])

    def test_heartbeat_and_zero_failures_are_normal(self):
        result = evaluate([self.heartbeat, self.success])
        self.assertEqual(result["failures"], 0)
        self.assertFalse(result["collector_gap"])

    def test_empty_result_means_loss_of_signal(self):
        result = evaluate([])
        self.assertFalse(result["burst"])
        self.assertTrue(result["collector_gap"])

    def test_query_error_has_no_valid_counts(self):
        self.assertEqual(evaluate(None), {"query_error": True})

    def test_window_includes_start_and_excludes_end(self):
        result = evaluate([sample(age, FAILURE) for age in (301, 300, 0, -1)])
        self.assertEqual(result["failures"], 1)

    def test_other_streams_cannot_trigger_or_mask_loss_of_signal(self):
        result = evaluate(
            [
                *[sample(age, FAILURE, environment="vps-pilot") for age in (24, 18, 12)],
                sample(8, HEARTBEAT, job="another-collector"),
            ]
        )
        self.assertEqual((result["failures"], result["heartbeats"]), (0, 0))
        self.assertFalse(result["burst"])
        self.assertTrue(result["collector_gap"])

    def test_rolling_window_spans_fixed_bucket_boundary(self):
        result = evaluate([sample(age, FAILURE) for age in (130, 120, 110)])
        self.assertTrue(result["burst"])

    def test_first_window_without_old_failures_recovers(self):
        result = evaluate([sample(301, FAILURE), self.heartbeat])
        self.assertEqual(result["failures"], 0)
        self.assertFalse(result["burst"])
        self.assertFalse(result["collector_gap"])


if __name__ == "__main__":
    unittest.main()

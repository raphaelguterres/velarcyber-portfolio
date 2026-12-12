from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stderr
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
import io
import json
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
from threading import Thread
import unittest
from unittest.mock import patch

import export_sentinel_events as exporter


EXPORTER = Path(__file__).with_name("export_sentinel_events.py")
RULE_ID = "dcr-00000000000000000000000000000000"
REQUEST_PATH = (
    f"/dataCollectionRules/{RULE_ID}/streams/Custom-VelarSshSanitized_CL"
    "?api-version=2023-01-01"
)
EVENT = {
    "TimeGenerated": "2026-12-07T12:00:00Z",
    "Job": "velar-ssh-journal",
    "Environment": "homologation",
    "Event": "ssh_auth_success",
}
FIRST_SYNTHETIC_ID = "372651b5-d912-469b-9aa8-84bd6a171228"
SECOND_SYNTHETIC_ID = "a01769b0-f951-4206-a150-7ce5cd084298"


def ndjson(**overrides):
    return json.dumps(EVENT | overrides).encode("ascii") + b"\n"


class MockIngestionHandler(BaseHTTPRequestHandler):
    def do_POST(self):
        body = self.rfile.read(int(self.headers["Content-Length"]))
        self.server.requests.append((self.path, dict(self.headers.items()), body))
        if not self.server.responses:
            self.send_error(500)
            return

        status = self.server.responses.pop(0)
        if status is None:
            # The body reached the API but the sender never received an acknowledgment.
            self.close_connection = True
            return

        self.send_response(status)
        if status == 429:
            self.send_header("Retry-After", self.server.retry_after)
        self.end_headers()

    def log_message(self, *_args):
        pass


class SentinelExporterTests(unittest.TestCase):
    def setUp(self):
        temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(temporary_directory.cleanup)
        self.quota = Path(temporary_directory.name) / "quota.sqlite3"

    def mock_api(self, *responses, retry_after="0"):
        server = HTTPServer(("127.0.0.1", 0), MockIngestionHandler)
        server.responses = list(responses)
        server.requests = []
        server.retry_after = retry_after
        thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)
        thread.start()
        self.addCleanup(thread.join, 2)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return server

    def command(self, endpoint, *, events=100, byte_limit=65536, attempts=3, synthetic_id=False):
        command = [
            str(EXPORTER),
            "--endpoint", endpoint,
            "--rule-id", RULE_ID,
            "--environment", "homologation",
            "--quota-db", str(self.quota),
            "--daily-byte-limit", str(byte_limit),
            "--daily-event-limit", str(events),
            "--mock-api",
            "--attempts", str(attempts),
            "--retry-delay", "0",
            "--timeout", "1",
        ]
        if synthetic_id:
            command.append("--synthetic-event-id")
        return command

    def run_export(self, port, *, data=None, **limits):
        command = self.command(f"http://127.0.0.1:{port}", **limits)
        return subprocess.run(
            [sys.executable, "-B", *command],
            input=ndjson() if data is None else data,
            capture_output=True,
            timeout=10,
        )

    def assert_result(self, result, status, *, attempts=None):
        self.assertEqual(result.returncode == 0, status == "accepted", result.stderr)
        self.assertTrue(result.stdout, result.stderr)
        summary = json.loads(result.stdout)
        self.assertEqual(summary["status"], status, summary)
        if attempts is not None:
            self.assertEqual(summary["attempts"], attempts, summary)

    def test_connection_refused_is_retried_within_attempt_limit(self):
        with socket.socket(socket.AF_INET) as closed_listener:
            # A reserved local port with no listening socket avoids a race over port reuse.
            closed_listener.bind(("127.0.0.1", 0))
            port = closed_listener.getsockname()[1]
            self.assert_result(self.run_export(port, attempts=2), "connection_failed", attempts=2)

    def test_rate_limit_retries_identical_sanitized_payload(self):
        server = self.mock_api(429, 204)
        result = self.run_export(server.server_port)
        self.assert_result(result, "accepted", attempts=2)
        self.assertEqual(len(server.requests), 2)
        self.assertEqual(server.requests[0][2], server.requests[1][2])
        for path, headers, body in server.requests:
            self.assertEqual(path, REQUEST_PATH)
            self.assertNotIn("authorization", {header.lower() for header in headers})
            self.assertEqual(json.loads(body), [EVENT])

    def test_mock_preserves_distinct_event_ids_and_replays_them_unchanged(self):
        server = self.mock_api(429, 204)
        data = ndjson(EventId=FIRST_SYNTHETIC_ID) + ndjson(EventId=SECOND_SYNTHETIC_ID)
        result = self.run_export(server.server_port, data=data, synthetic_id=True)
        self.assert_result(result, "accepted", attempts=2)
        self.assertEqual(len(server.requests), 2)
        first_body, second_body = (request[2] for request in server.requests)
        self.assertEqual(first_body, second_body)
        self.assertEqual(json.loads(first_body), [
            EVENT | {"EventId": FIRST_SYNTHETIC_ID},
            EVENT | {"EventId": SECOND_SYNTHETIC_ID},
        ])

    def test_event_id_is_rejected_without_explicit_synthetic_mode(self):
        server = self.mock_api(204)
        result = self.run_export(server.server_port, data=ndjson(EventId=FIRST_SYNTHETIC_ID))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b"exactly the four sanitized fields", result.stderr)
        self.assertFalse(server.requests)

    def test_synthetic_event_id_rejects_non_uuid_before_delivery(self):
        server = self.mock_api(204)
        result = self.run_export(server.server_port, data=ndjson(EventId="fixture"), synthetic_id=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b"lowercase UUIDv4", result.stderr)
        self.assertFalse(server.requests)

    def test_synthetic_event_id_mode_is_rejected_without_mock_api(self):
        server = self.mock_api(204)
        command = self.command(f"http://127.0.0.1:{server.server_port}", synthetic_id=True)
        command.remove("--mock-api")
        result = subprocess.run(
            [sys.executable, "-B", *command],
            input=ndjson(EventId=FIRST_SYNTHETIC_ID), capture_output=True, timeout=10,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b"available only with --mock-api", result.stderr)
        self.assertFalse(server.requests)

    def test_missing_ack_does_not_resend_a_received_batch(self):
        server = self.mock_api(None, 204)
        result = self.run_export(server.server_port)
        self.assert_result(result, "ambiguous_delivery", attempts=1)
        self.assertEqual(len(server.requests), 1)
        self.assertEqual(json.loads(server.requests[0][2]), [EVENT])

    def test_long_retry_after_stops_without_an_early_request(self):
        server = self.mock_api(429, 204, retry_after="120")
        self.assert_result(self.run_export(server.server_port), "throttled", attempts=1)
        self.assertEqual(len(server.requests), 1)

    def test_bad_request_is_not_retried(self):
        server = self.mock_api(400, 204)
        self.assert_result(self.run_export(server.server_port), "rejected", attempts=1)
        self.assertEqual(len(server.requests), 1)

    def test_server_error_does_not_replay_a_batch_with_uncertain_receipt(self):
        server = self.mock_api(503, 204)
        result = self.run_export(server.server_port)
        self.assert_result(result, "ambiguous_delivery", attempts=1)
        summary = json.loads(result.stdout)
        self.assertEqual(summary["http_status"], 503)
        self.assertEqual(summary["records"], 1)
        self.assertEqual(len(server.requests), 1)
        self.assertEqual(summary["payload_bytes"], len(server.requests[0][2]))

    def test_retry_counts_toward_daily_events_and_survives_process_restart(self):
        server = self.mock_api(429, 204)
        port = server.server_port
        self.assert_result(self.run_export(port, events=1), "quota_exceeded", attempts=1)
        self.assert_result(self.run_export(port, events=1), "quota_exceeded", attempts=0)
        self.assertEqual(len(server.requests), 1)

    def test_daily_byte_limit_accepts_boundary_and_blocks_next_process(self):
        server = self.mock_api(204, 204)
        port = server.server_port
        payload_size = len(json.dumps([EVENT], separators=(",", ":")).encode("ascii"))
        self.assert_result(self.run_export(port, byte_limit=payload_size), "accepted", attempts=1)
        self.assert_result(
            self.run_export(port, byte_limit=payload_size), "quota_exceeded", attempts=0,
        )
        self.assertEqual(len(server.requests), 1)
        self.assertEqual(len(server.requests[0][2]), payload_size)

    def test_concurrent_processes_reserve_quota_atomically(self):
        server = self.mock_api(204, 204)
        with ThreadPoolExecutor(max_workers=2) as executor:
            processes = [
                executor.submit(self.run_export, server.server_port, events=1) for _ in range(2)
            ]
            results = sorted(
                (process.result() for process in processes), key=lambda result: result.returncode,
            )
        self.assert_result(results[0], "accepted", attempts=1)
        self.assert_result(results[1], "quota_exceeded", attempts=0)
        self.assertEqual(len(server.requests), 1)

    def test_invalid_private_field_prevents_all_network_delivery(self):
        server = self.mock_api(204)
        invalid_record = ndjson() + ndjson(message="synthetic-private-marker")
        result = self.run_export(server.server_port, data=invalid_record)
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn(b"synthetic-private-marker", result.stdout + result.stderr)
        self.assertEqual(server.requests, [])

    def test_pilot_pair_refuses_partial_input_before_reading_the_token_or_sending(self):
        endpoint = "https://fixture.brazilsouth.ingest.monitor.azure.com"
        approval_file = self.quota.with_name("approval.json")
        now = datetime.now(timezone.utc)
        approval_file.write_text(json.dumps({
            "endpoint": endpoint,
            "rule_id": RULE_ID,
            "starts_at": (now - timedelta(minutes=5)).isoformat(),
            "ends_at": (now + timedelta(minutes=5)).isoformat(),
        }), encoding="utf-8")
        command = self.command(endpoint)
        command.remove("--mock-api")
        command[command.index("--environment") + 1] = "vps-pilot"
        command.extend(["--stable-event-id", "--pilot-pair", "--token-file", "unused-token",
                        "--pilot-approval-file", str(approval_file)])
        source = ndjson(Environment="vps-pilot", EventId="j1_" + "a" * 64)
        with (
            patch.object(sys, "argv", command),
            patch.object(sys, "stdin") as stdin,
            patch.object(exporter, "read_bearer") as read_token,
            patch.object(exporter, "export") as send,
            redirect_stderr(io.StringIO()) as diagnostic,
            self.assertRaises(SystemExit) as error,
        ):
            stdin.buffer = io.BytesIO(source)
            exporter.main()
        self.assertEqual(error.exception.code, 2)
        self.assertIn("exactly one SSH success and one collector heartbeat", diagnostic.getvalue())
        read_token.assert_not_called()
        send.assert_not_called()
        self.assertFalse(self.quota.exists())

    def test_mock_mode_rejects_non_loopback_endpoint_before_delivery(self):
        command = self.command("http://192.0.2.1:8000")
        with (
            patch.object(sys, "argv", command),
            patch.object(exporter, "export") as send,
            redirect_stderr(io.StringIO()) as diagnostic,
            self.assertRaises(SystemExit) as error,
        ):
            exporter.main()
        self.assertEqual(error.exception.code, 2)
        self.assertIn("mock API requires HTTP on 127.0.0.1", diagnostic.getvalue())
        send.assert_not_called()
        self.assertFalse(self.quota.exists())


if __name__ == "__main__":
    unittest.main()

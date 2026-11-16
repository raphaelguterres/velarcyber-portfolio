"""Check the lab access log contract on real HTTP 200 and 502 responses."""

import argparse
import json
from pathlib import Path

LOGGER = "http.log.access.velar_access"
PRIVATE_FIELDS = {"request", "resp_headers", "user_id"}
MARKERS = ("velar-query-marker", "velar-header-marker")


def validate(events_path, selected_status):
    statuses = {}
    for line_number, line in enumerate(events_path.read_text(encoding="utf-8").splitlines(), 1):
        event = json.loads(line)
        if PRIVATE_FIELDS.intersection(event) or any(marker in line for marker in MARKERS):
            raise SystemExit(f"Unexpected private field or test marker on log line {line_number}")
        if event.get("logger") != LOGGER:
            raise SystemExit(f"Unexpected logger on line {line_number}")
        if type(event.get("http_status")) is not int or not isinstance(event.get("duration"), (int, float)):
            raise SystemExit(f"Missing numeric status or duration on line {line_number}")
        if not isinstance(event.get("ts"), (int, float)):
            raise SystemExit(f"Missing timestamp on line {line_number}")
        statuses[event["http_status"]] = line

    if not {200, 502} <= statuses.keys():
        raise SystemExit(f"Expected HTTP 200 and 502 in log, got {sorted(statuses)}")
    if selected_status is None:
        print("Caddy telemetry passed: HTTP 200/502, JSON fields and privacy checks.")
    else:
        print(statuses[selected_status])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("events", type=Path)
    parser.add_argument('--select-status', type=int, choices=(200, 502))
    args = parser.parse_args()
    validate(args.events, args.select_status)

"""Print fixed-clock Sentinel queries for synthetic SSH and heartbeat acceptance."""

import argparse
from datetime import datetime, timedelta, timezone
import json

from render_sentinel_scheduled_rule import VPS_ENVIRONMENT, render_rule


START = datetime(2026, 12, 9, tzinfo=timezone.utc)
JOB = "velar-ssh-journal"
AUTH_FAILURE = "ssh_auth_failure"
HEARTBEAT = "collector_heartbeat"
CASES = {
    "ssh-abaixo-limiar": ("burst", 300, 0),
    "ssh-disparo": ("burst", 600, 1),
    "ssh-recuperacao": ("burst", 900, 0),
    "heartbeat-normal": ("collector-gap", 600, 0),
    "heartbeat-no-limite": ("collector-gap", 1350, 0),
    "heartbeat-perda": ("collector-gap", 1351, 1),
    "heartbeat-recuperacao": ("collector-gap", 1500, 0),
}


def fixture_events():
    return (
        (245, 250, "ssh-1", JOB, VPS_ENVIRONMENT, AUTH_FAILURE),
        (295, 296, "ssh-2", JOB, VPS_ENVIRONMENT, AUTH_FAILURE),
        (301, 302, "ssh-3", JOB, VPS_ENVIRONMENT, AUTH_FAILURE),
        (245, 405, "ssh-1", JOB, VPS_ENVIRONMENT, AUTH_FAILURE),
        (290, 291, "other-job-failure", "outro-coletor", VPS_ENVIRONMENT, AUTH_FAILURE),
        (290, 291, "lab-failure", JOB, "homologation", AUTH_FAILURE),
        (450, 455, "heartbeat-1", JOB, VPS_ENVIRONMENT, HEARTBEAT),
        (450, 1340, "heartbeat-1", JOB, VPS_ENVIRONMENT, HEARTBEAT),
        (1300, 1301, "other-job-heartbeat", "outro-coletor", VPS_ENVIRONMENT, HEARTBEAT),
        (1300, 1301, "lab-heartbeat", JOB, "homologation", HEARTBEAT),
        (1340, 1341, "", JOB, VPS_ENVIRONMENT, HEARTBEAT),
        (1340, 1341, "ssh-4", JOB, VPS_ENVIRONMENT, AUTH_FAILURE),
        (1440, 1441, "heartbeat-2", JOB, VPS_ENVIRONMENT, HEARTBEAT),
        (1600, 1601, "future-heartbeat", JOB, VPS_ENVIRONMENT, HEARTBEAT),
    )


def timestamp(seconds):
    utc = (START + timedelta(seconds=seconds)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return f"datetime({utc})"


def source_table():
    schema = (
        "TimeGenerated:datetime, Job:string, Environment:string, Event:string, "
        "EventId:string, SyntheticArrivedAt:datetime"
    )
    rows = []
    for source, arrival, event_id, job, environment, event in fixture_events():
        values = [timestamp(source), *(json.dumps(label) for label in (job, environment, event, event_id)),
                  timestamp(arrival)]
        rows.append("  " + ", ".join(values))
    return f"let VelarSshSanitized_CL = datatable({schema}) [\n" + ",\n".join(rows) + "\n];\n"


def replace_once(text, original, replacement):
    if text.count(original) != 1:
        raise ValueError(f"Expected one occurrence of the fixture anchor {original!r}")
    return text.replace(original, replacement, 1)


def fixed_query(rule, as_of):
    query = render_rule(rule, VPS_ENVIRONMENT)["properties"]["query"]
    query = replace_once(query, "now()", as_of)
    if rule == "burst":
        return replace_once(query, "ingestion_time()", "SyntheticArrivedAt")
    # Only rows available as of this instant are visible to the heartbeat rule.
    return replace_once(
        query,
        "VelarSshSanitized_CL\n",
        "VelarSshSanitized_CL\n| where SyntheticArrivedAt <= evaluationEnd\n",
    )


def fixture_query(case):
    rule, seconds, _ = CASES[case]
    return source_table() + fixed_query(rule, timestamp(seconds))


def matrix_query():
    parts = [source_table()]
    for rule, name in (("burst", "burstAt"), ("collector-gap", "gapAt")):
        parts.append(f"let {name} = (AsOf:datetime) {{\n{fixed_query(rule, 'AsOf').rstrip()}\n}};\n")

    branches = []
    for case, (rule, seconds, expected) in CASES.items():
        name = "burstAt" if rule == "burst" else "gapAt"
        branches.append(
            f'({name}({timestamp(seconds)}) | summarize Matches=count() '
            f'| extend Scenario="{case}", Expected={expected})'
        )
    parts.append("union\n" + ",\n".join(branches))
    parts.append("\n| project Scenario, Matches, Expected, Passed = Matches == Expected\n| order by Scenario asc\n")
    return "".join(parts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    output = parser.add_mutually_exclusive_group(required=True)
    output.add_argument("--case", choices=CASES)
    output.add_argument("--matrix", action="store_true")
    args = parser.parse_args()
    print(matrix_query() if args.matrix else fixture_query(args.case), end="")


if __name__ == "__main__":
    main()

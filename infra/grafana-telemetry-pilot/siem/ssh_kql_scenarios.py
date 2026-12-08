"""Gera consultas KQL autocontidas com dados sintéticos e relógio fixo."""

import argparse
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from importlib.metadata import version
import json
from pathlib import Path


START = datetime(2026, 12, 7, tzinfo=timezone.utc)
JOB = "velar-ssh-journal"
ENVIRONMENT = "homologation"
CLOCK = "let windowEnd = now();"
QUERY_FILE = Path(__file__).with_name("ssh-window.kql")


@dataclass(frozen=True)
class Scenario:
    seconds: int
    failures: int
    successes: int
    heartbeats: int
    burst: bool
    collector_gap: bool

    def expected(self):
        return {
            "Failures": self.failures,
            "Successes": self.successes,
            "Heartbeats": self.heartbeats,
            "Burst": self.burst,
            "CollectorGap": self.collector_gap,
        }


SCENARIOS = {
    "normal": Scenario(45, 0, 1, 1, False, False),
    "abaixo-do-limiar": Scenario(62, 2, 1, 1, False, False),
    "disparo": Scenario(63, 3, 1, 1, True, False),
    "recuperacao": Scenario(363, 0, 0, 1, False, False),
    "perda-de-sinal": Scenario(571, 0, 0, 0, False, True),
    "sinal-restaurado": Scenario(601, 0, 0, 1, False, False),
    "coexistencia": Scenario(63, 3, 1, 0, True, True),
}

TIMELINE = (
    (30, JOB, ENVIRONMENT, "collector_heartbeat"),
    (40, JOB, ENVIRONMENT, "ssh_auth_success"),
    (60, JOB, ENVIRONMENT, "ssh_auth_failure"),
    (61, JOB, ENVIRONMENT, "ssh_auth_failure"),
    (62, JOB, ENVIRONMENT, "ssh_auth_failure"),
    (62, JOB, "vps-pilot", "ssh_auth_failure"),
    (62, "outro-coletor", ENVIRONMENT, "collector_heartbeat"),
    (270, JOB, ENVIRONMENT, "collector_heartbeat"),
    (600, JOB, ENVIRONMENT, "collector_heartbeat"),
)


def timestamp(seconds):
    return "datetime(" + (START + timedelta(seconds=seconds)).isoformat().replace("+00:00", "Z") + ")"


def query_for(name):
    source = QUERY_FILE.read_text(encoding="utf-8")
    if source.count(CLOCK) != 1:
        raise ValueError("Esperava uma única declaração da janela na consulta candidata.")

    rows = []
    for seconds, job, environment, event in TIMELINE:
        if name == "coexistencia" and job == JOB and event == "collector_heartbeat":
            continue
        row = [timestamp(seconds), *(json.dumps(value) for value in (job, environment, event))]
        rows.append("  " + ", ".join(row))

    table = "let VelarSshSanitized_CL = datatable(TimeGenerated:datetime, Job:string, Environment:string, Event:string) [\n"
    table += ",\n".join(rows) + "\n];\n"
    scenario = SCENARIOS[name]
    return table + source.replace(CLOCK, f"let windowEnd = {timestamp(scenario.seconds)};", 1)


def run_local():
    import duckdb
    import duckdb_kql

    cases = []
    with duckdb.connect(":memory:") as connection:
        for name, scenario in SCENARIOS.items():
            expected = scenario.expected()
            result = duckdb_kql.query(connection, query_for(name), allow_write=False)
            rows = result.fetchall()
            if len(rows) != 1:
                raise ValueError(f"{name}: esperava uma linha, recebi {len(rows)}.")
            row = dict(zip(result.columns, rows[0], strict=True))
            actual = {field: row[field] for field in expected}
            if actual != expected:
                raise ValueError(f"{name}: esperava {expected}, recebi {actual}.")
            cases.append({"scenario": name, "expected": expected, "actual": actual})

    query_text = QUERY_FILE.read_text(encoding="utf-8")
    return {
        "execution": "local_synthetic",
        "executed_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "duckdb_kql_version": version("duckdb-kql"),
        "duckdb_version": version("duckdb"),
        "query_sha256_utf8_lf": sha256(query_text.encode("utf-8")).hexdigest(),
        "passed": len(cases),
        "cases": cases,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    output = parser.add_mutually_exclusive_group(required=True)
    output.add_argument("--case", choices=SCENARIOS, help="Imprime a consulta de um cenário.")
    output.add_argument("--all-json", action="store_true", help="Imprime todas as consultas e expectativas em JSON.")
    output.add_argument("--run-local", action="store_true", help="Executa e confere as consultas com duckdb-kql.")
    args = parser.parse_args()

    if args.case:
        print(query_for(args.case), end="")
    elif args.run_local:
        print(json.dumps(run_local(), indent=2, ensure_ascii=True))
    else:
        results = [
            {"scenario": name, "query": query_for(name), "expected": case.expected()}
            for name, case in SCENARIOS.items()
        ]
        print(json.dumps(results, indent=2, ensure_ascii=True))


if __name__ == "__main__":
    main()

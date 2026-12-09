"""Render a disabled Sentinel rule with an explicit source scope."""

import argparse
import json
from pathlib import Path


RULE_DIRECTORY = Path(__file__).resolve().parent
LAB_ENVIRONMENT = "homologation"
VPS_ENVIRONMENT = "vps-pilot"


def render_rule(rule, environment=LAB_ENVIRONMENT):
    if environment not in (LAB_ENVIRONMENT, VPS_ENVIRONMENT):
        raise ValueError("Unsupported Sentinel rule environment")
    live = environment == VPS_ENVIRONMENT
    prefix = "VELAR VPS" if live else "VELAR LAB"
    scope = "da VPS da VELAR" if live else "de homologação"

    if rule == "burst":
        query = (RULE_DIRECTORY / "ssh-scheduled-burst.kql").read_text(encoding="utf-8")
        if live:
            lab_filter = 'Environment == "homologation"'
            if query.count(lab_filter) != 1:
                raise ValueError("Expected exactly one environment filter in the burst query")
            query = query.replace(lab_filter, 'Environment == "vps-pilot"')
            query = query.replace("Candidato para homologação", "Consulta da VPS", 1)
        properties = {
            "displayName": f"{prefix} - Rajada de falhas SSH",
            "description": f"Detecta três falhas SSH distintas em cinco minutos no fluxo {scope}.",
            "query": query,
            "severity": "Low",
            "customDetails": {
                "WindowStart": "WindowStart",
                "Failures": "Failures",
                "PreviousFailures": "PreviousFailures",
            },
        }
    elif rule == "collector-gap":
        if live:
            query = (RULE_DIRECTORY / "ssh-vps-collector-gap.kql").read_text(encoding="utf-8")
        else:
            state_query = (RULE_DIRECTORY / "ssh-window.kql").read_text(encoding="utf-8")
            query = state_query.rstrip() + "\n| where CollectorGap\n"
        gap_minutes = "15" if live else "cinco"
        properties = {
            "displayName": f"{prefix} - Perda do sinal SSH",
            "description": f"Detecta {gap_minutes} minutos sem sinal de atividade do coletor {scope}.",
            "query": query,
            "severity": "Informational",
            "customDetails": {"WindowStart": "WindowStart", "Heartbeats": "Heartbeats"},
        }
    else:
        raise ValueError("Unsupported Sentinel scheduled rule")

    return {
        "kind": "Scheduled",
        "properties": properties | {
            "enabled": False,
            "queryFrequency": "PT5M",
            "queryPeriod": "PT30M",
            "triggerOperator": "GreaterThan",
            "triggerThreshold": 0,
            "suppressionDuration": "PT30M" if live and rule == "collector-gap" else "PT5M",
            "suppressionEnabled": live and rule == "collector-gap",
            "eventGroupingSettings": {"aggregationKind": "SingleAlert"},
            "incidentConfiguration": {"createIncident": False},
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rule", required=True, choices=("burst", "collector-gap"))
    parser.add_argument("--environment", choices=(LAB_ENVIRONMENT, VPS_ENVIRONMENT), default=LAB_ENVIRONMENT)
    parser.add_argument("--query-only", action="store_true")
    args = parser.parse_args()
    draft = render_rule(args.rule, args.environment)
    if args.query_only:
        print(draft["properties"]["query"], end="")
    else:
        print(json.dumps(draft, indent=2))


if __name__ == "__main__":
    main()

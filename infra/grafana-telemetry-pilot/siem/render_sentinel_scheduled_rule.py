"""Render a disabled Sentinel test rule as JSON on stdout."""

import argparse
import json
from pathlib import Path


RULE_DIRECTORY = Path(__file__).resolve().parent


def render_rule(rule):
    if rule == "burst":
        properties = {
            "displayName": "VELAR LAB - Rajada de falhas SSH",
            "description": "Detecta três falhas SSH distintas em cinco minutos no fluxo de homologação.",
            "query": (RULE_DIRECTORY / "ssh-scheduled-burst.kql").read_text(encoding="utf-8"),
            "severity": "Low",
            "customDetails": {
                "WindowStart": "WindowStart",
                "Failures": "Failures",
                "PreviousFailures": "PreviousFailures",
            },
        }
    else:
        query = (RULE_DIRECTORY / "ssh-window.kql").read_text(encoding="utf-8")
        properties = {
            "displayName": "VELAR LAB - Perda do sinal SSH",
            "description": "Detecta cinco minutos sem sinal de atividade do coletor de homologação.",
            "query": query.rstrip() + "\n| where CollectorGap\n",
            "severity": "Informational",
            "customDetails": {"WindowStart": "WindowStart", "Heartbeats": "Heartbeats"},
        }

    return {
        "kind": "Scheduled",
        "properties": properties | {
            "enabled": False,
            "queryFrequency": "PT5M",
            "queryPeriod": "PT30M",
            "triggerOperator": "GreaterThan",
            "triggerThreshold": 0,
            "suppressionDuration": "PT5M",
            "suppressionEnabled": False,
            "eventGroupingSettings": {"aggregationKind": "SingleAlert"},
            "incidentConfiguration": {"createIncident": False},
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rule", required=True, choices=("burst", "collector-gap"))
    args = parser.parse_args()
    print(json.dumps(render_rule(args.rule), indent=2))


if __name__ == "__main__":
    main()

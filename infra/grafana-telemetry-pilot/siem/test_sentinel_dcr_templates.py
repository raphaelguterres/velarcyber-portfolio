"""Check the compatible Sentinel DCR contracts for homologation and the VPS pilot."""

import json
from pathlib import Path
import unittest


DIRECTORY = Path(__file__).resolve().parent
STREAM = "Custom-VelarSshSanitizedV2"


class SentinelDcrTemplateTests(unittest.TestCase):
    def test_templates_filter_one_environment_and_share_the_table_schema(self):
        table = json.loads((DIRECTORY / "sentinel-table.schema.json").read_text(encoding="utf-8"))
        schema = table["properties"]["schema"]
        table_columns = [(column["name"], column["type"].lower()) for column in schema["columns"]]
        projection = ", ".join(name for name, _ in table_columns)
        vps_event_id_filter = 'EventId matches regex "^j1_[0-9a-f]{64}$"'
        cases = (
            (
                "sentinel-dcr.template.json", "vps-pilot", "velar-ssh-pilot",
                "isolated-workspace", vps_event_id_filter,
            ),
            (
                "sentinel-dcr-homologation.template.json", "homologation", "velar-ssh-test",
                "isolated-workspace", "isnotempty(EventId)",
            ),
            (
                "sentinel-dcr-vps-pilot.template.json", "vps-pilot", "velar-ssh-vps-pilot",
                "commercial-pilot-workspace", vps_event_id_filter,
            ),
        )

        for filename, environment, destination, workspace, event_id_filter in cases:
            with self.subTest(template=filename):
                template = json.loads((DIRECTORY / filename).read_text(encoding="utf-8"))
                self.assertEqual(template["location"], f"<{workspace}-region>")
                self.assertEqual(template["kind"], "Direct")
                properties = template["properties"]
                self.assertEqual(set(properties["streamDeclarations"]), {STREAM})
                columns = properties["streamDeclarations"][STREAM]["columns"]
                self.assertEqual([(column["name"], column["type"]) for column in columns], table_columns)
                self.assertEqual(properties["destinations"]["logAnalytics"], [{
                    "name": destination,
                    "workspaceResourceId": f"<{workspace}-resource-id>",
                }])
                flow, = properties["dataFlows"]
                self.assertEqual(flow["streams"], [STREAM])
                self.assertEqual(flow["destinations"], [destination])
                self.assertEqual(flow["outputStream"], f"Custom-{schema['name']}")
                self.assertEqual(
                    flow["transformKql"],
                    'source | where Job == "velar-ssh-journal" and '
                    f'Environment == "{environment}" and {event_id_filter} | project {projection}',
                )

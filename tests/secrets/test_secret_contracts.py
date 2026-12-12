import json
import unittest
from pathlib import Path

from check_import_boundaries import inspect_graph
from eaag_domain.context import ScopeSelector
from eaag_domain.secrets import SecretOperation, SecretPurpose, SecretReference

ROOT = Path(__file__).resolve().parents[2]


class SecretContractTests(unittest.TestCase):
    def test_reference_fixture_and_enum_parity(self):
        definitions = json.loads(
            (ROOT / "schemas/platform/foundation.schema.json").read_text(encoding="utf-8")
        )["$defs"]
        wire = json.loads(
            (ROOT / "examples/platform/SecretReference.json").read_text(encoding="utf-8")
        )
        reference = SecretReference(
            wire["secretId"],
            wire["providerId"],
            ScopeSelector.parse(wire["scope"]).scope,
            wire["version"],
            SecretPurpose(wire["purpose"]),
        )
        self.assertEqual(reference.secret_id, wire["secretId"])
        self.assertEqual(
            set(SecretPurpose), set(definitions["SecretReference"]["properties"]["purpose"]["enum"])
        )
        self.assertEqual(
            set(SecretOperation),
            set(
                definitions["SecretResolutionResult"]["properties"]["capabilities"]["items"]["enum"]
            ),
        )

    def test_only_explicit_fixture_modules_can_import_secret_application_ports(self):
        graph, violations = inspect_graph()
        self.assertEqual(violations, [])
        users = {
            module
            for module, dependencies in graph.items()
            if any(item.startswith("eaag_application.secrets") for item in dependencies)
        }
        self.assertEqual(
            users,
            {
                "eaag_application.secrets.audit",
                "eaag_application.secrets.service",
                "eaag_application.testing.secret_authority",
                "eaag_application.testing.secret_policy",
                "eaag_application.testing.secrets",
            },
        )

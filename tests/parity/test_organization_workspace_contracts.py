"""Check explicit mappings against canonical schema, not duplicated DTO definitions."""

import json
import unittest
from datetime import datetime
from pathlib import Path

from eaag_application.organizations.mapping import (
    organization_settings_to_contract,
    organization_to_contract,
    principal_to_contract,
    workspace_settings_to_contract,
    workspace_to_contract,
)
from eaag_domain.organizations import (
    Organization,
    OrganizationSettings,
    OrganizationStatus,
    Workspace,
    WorkspaceSettings,
    WorkspaceStatus,
)
from eaag_domain.values import (
    BusinessTimezone,
    ConcurrencyVersion,
    OrganizationId,
    PrincipalReference,
    PrincipalType,
    ResourceName,
    ResourceReference,
    WorkspaceId,
)
from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource

ROOT = Path(__file__).resolve().parents[2]


class CanonicalParityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        document = json.loads((ROOT / "schemas/platform/foundation.schema.json").read_text())
        cls.registry = Registry().with_resource(document["$id"], Resource.from_contents(document))
        cls.base = document["$id"]

    def fixture(self, name):
        return json.loads((ROOT / "examples/platform" / (name + ".json")).read_text())

    def validate(self, definition, value):
        Draft202012Validator(
            {"$ref": self.base + "#/$defs/" + definition},
            registry=self.registry,
            format_checker=FormatChecker(),
        ).validate(value)

    def owner(self, value):
        return PrincipalReference(value["principalId"], PrincipalType(value["principalType"]))

    def test_organization_fixture_round_trip(self):
        value = self.fixture("Organization")
        settings = value["settings"]
        org = Organization(
            OrganizationId(value["organizationId"]),
            ResourceName(value["name"]),
            self.owner(value["owner"]),
            OrganizationSettings(
                BusinessTimezone(settings["businessTimezone"]), settings["locale"]
            ),
            OrganizationStatus(value["status"]),
            ConcurrencyVersion(value["version"]),
            datetime.fromisoformat(value["createdAt"]),
            datetime.fromisoformat(value["updatedAt"]),
        )
        result = organization_to_contract(org)
        self.validate("Organization", result)
        self.assertEqual(result, value)
        self.assertNotIn("pending_events", result)

    def test_workspace_fixture_round_trip(self):
        value = self.fixture("Workspace")
        settings = value["settings"]
        workspace = Workspace(
            WorkspaceId(value["workspaceId"]),
            OrganizationId(value["organizationId"]),
            ResourceName(value["name"]),
            self.owner(value["owner"]),
            WorkspaceSettings(
                tuple(
                    ResourceReference(ref["resourceId"], ref["revision"])
                    for ref in settings["policyRefs"]
                )
            ),
            WorkspaceStatus(value["status"]),
            ConcurrencyVersion(value["version"]),
            datetime.fromisoformat(value["createdAt"]),
            datetime.fromisoformat(value["updatedAt"]),
        )
        result = workspace_to_contract(workspace)
        self.validate("Workspace", result)
        self.assertEqual(result, value)

    def test_optional_settings_fields_and_explicit_timezone(self):
        settings = OrganizationSettings(
            BusinessTimezone("UTC"), "en", "policy-retain", "policy-local"
        )
        self.validate("OrganizationSettings", organization_settings_to_contract(settings))
        workspace = WorkspaceSettings(
            (ResourceReference("policy-a", "rev-1"),), BusinessTimezone("UTC")
        )
        shape = workspace_settings_to_contract(workspace)
        self.assertEqual(shape["businessTimezone"], "UTC")
        # WorkspaceSettings is an inline canonical schema, not a second file/type contract.
        schema = json.loads((ROOT / "schemas/platform/foundation.schema.json").read_text())
        Draft202012Validator(
            {"$ref": self.base + "#/$defs/Workspace/properties/settings"},
            registry=self.registry,
        ).validate(shape)
        self.assertEqual(
            set(schema["$defs"]["Workspace"]["required"]), set(self.fixture("Workspace"))
        )

    def test_all_principal_variants_are_canonical(self):
        for principal_type in PrincipalType:
            shape = principal_to_contract(PrincipalReference("synthetic-principal", principal_type))
            self.validate("PrincipalReference", shape)


if __name__ == "__main__":
    unittest.main()

"""Canonical AuditEvent schema parity: supported event and redacted-metadata mapping."""

import json
import unittest
from pathlib import Path

from audit_fixtures import event
from eaag_application.audit.mapping import audit_event_contract
from eaag_domain.audit import ActorResolution, EventType, Outcome, RedactedMetadata
from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource

ROOT = Path(__file__).resolve().parents[2]


class AuditContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.registry = Registry()
        for path in (ROOT / "schemas").rglob("*.json"):
            data = json.loads(path.read_text())
            if "$id" not in data:
                continue
            cls.registry = cls.registry.with_resource(data["$id"], Resource.from_contents(data))
        schema = json.loads((ROOT / "schemas/platform/foundation.schema.json").read_text())
        cls.validator = Draft202012Validator(
            {"$ref": schema["$id"] + "#/$defs/AuditEvent"},
            registry=cls.registry,
            format_checker=FormatChecker(),
        )

    def test_supported_event_maps_to_canonical_schema(self):
        self.validator.validate(audit_event_contract(event()))

    def test_unresolved_authentication_denial_maps(self):
        value = event(
            event_type=EventType.AUTHENTICATION,
            outcome=Outcome.DENIED,
            principal=None,
            actor_resolution=ActorResolution.UNRESOLVED,
        )
        self.validator.validate(audit_event_contract(value))

    def test_workspace_scope_and_optional_fields_map(self):
        from eaag_domain.governance import Scope
        from eaag_domain.values import WorkspaceId

        value = event(
            scope=Scope("workspace", event().scope.organization_id, WorkspaceId("ws-a")),
            execution_id="execution-1",
            policy_decision_id="decision-1",
            redacted_metadata=RedactedMetadata(
                changed_field_names=("status",),
                attempt_id="attempt-1",
                destination_id="destination-1",
            ),
        )
        mapped = audit_event_contract(value)
        self.validator.validate(mapped)
        self.assertEqual(mapped["executionId"], "execution-1")
        self.assertEqual(mapped["redactedMetadata"]["attemptId"], "attempt-1")

    def test_unknown_event_type_is_not_representable(self):
        from eaag_domain.errors import InvalidValue

        with self.assertRaises(InvalidValue):
            event(event_type="unknown-type")

    def test_historical_audit_examples_remain_valid(self):
        for name in ("AuditEvent.json", "AuditEvent-unresolved.json"):
            value = json.loads((ROOT / "examples/platform" / name).read_text())
            self.validator.validate(value)

    def test_invalid_audit_example_still_invalid(self):
        path = ROOT / "examples/platform/invalid-AuditEvent.json"
        if path.exists():
            value = json.loads(path.read_text())
            self.assertFalse(self.validator.is_valid(value))

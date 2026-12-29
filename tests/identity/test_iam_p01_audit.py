"""Canonical registration and read-only capacity preflight; Owner executes tests."""

import unittest
import hashlib
from dataclasses import replace
from datetime import UTC, datetime
from unittest.mock import patch

from eaag_domain.audit import ActorResolution, AuditEvent, AuditResource, EventType, Outcome
from eaag_domain.audit.iam import validate_iam_event
from eaag_domain.errors import DependencyUnavailable, InvalidValue
from eaag_domain.governance import Scope
from eaag_domain.values import PrincipalReference, PrincipalType
from eaag_persistence.iam_capacity import audit_capacity_preflight
from eaag_persistence.platform_audit import _validate_representation
from eaag_persistence.platform_history import PlatformHistoryCheckpoint


class IAMAudit(unittest.TestCase):
    def event(self):
        return AuditEvent(
            "audit-a", EventType.PRINCIPAL_CHANGE, datetime.now(UTC), Scope("platform"),
            "identity.update", Outcome.SUCCEEDED, "iam-p01", "request-a", "request-a",
            "internal", ActorResolution.AUTHENTICATED,
            principal=PrincipalReference("actor-a", PrincipalType.HUMAN_USER),
            resource=AuditResource("person-a", "principal"),
        )

    def test_registered_iam_records_do_not_relabel_legacy_identity_events(self):
        event = self.event()
        validate_iam_event(event)
        _validate_representation(event)
        with self.assertRaises(InvalidValue):
            validate_iam_event(replace(event, event_type=EventType.AUTHENTICATION))

    def test_denial_has_no_target_disclosure(self):
        event = replace(self.event(), outcome=Outcome.DENIED,
                        event_type=EventType.AUTHORIZATION_DENIED)
        with self.assertRaises(InvalidValue):
            validate_iam_event(event)
        validate_iam_event(replace(event, resource=None))

    def test_capacity_does_not_invent_storage_or_outbox_admission(self):
        body = "fp005_platform_chain_lock fp005_platform_chain_advance"
        class Rows:
            def mappings(self): return self
            def one(self):
                return {"body": body, "owner": "eaag_s02_owner", "prosecdef": False,
                        "proconfig": ["search_path=pg_catalog"]}
        with patch("eaag_persistence.iam_capacity.verify_platform_history_with_executor",
                   return_value=PlatformHistoryCheckpoint(8000, "a" * 64, 8000)):
            report = audit_capacity_preflight(lambda *args: Rows(), target_verified=True, planned_events=50,
                approved_body_sha256=hashlib.sha256(body.encode()).hexdigest())
        self.assertIsNone(report["permanentLifetimeCeiling"])
        self.assertFalse(report["protectedWorkloadAdmitted"])
        self.assertFalse(report["outboxAndStorageCapacityAssessed"])

    def test_capacity_requires_positive_target_and_installed_contract(self):
        with self.assertRaises(InvalidValue):
            audit_capacity_preflight(lambda *args: None, target_verified=False, planned_events=1, approved_body_sha256="a" * 64)
        class Rows:
            def mappings(self): return self
            def one(self): return {"body": "count(*) >= 4096", "owner": "eaag_s02_owner",
                                  "prosecdef": False, "proconfig": ["search_path=pg_catalog"]}
        with self.assertRaises(DependencyUnavailable):
            audit_capacity_preflight(lambda *args: Rows(), target_verified=True, planned_events=1, approved_body_sha256="a" * 64)

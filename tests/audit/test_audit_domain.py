"""Audit domain tests: typed immutable facts, identity, scope, sensitive-data and integrity."""

import unittest
from dataclasses import FrozenInstanceError, replace
from datetime import datetime, timedelta, timezone

from audit_fixtures import AT, ORG_SCOPE, event
from eaag_domain.audit import (
    SENSITIVE_CANARY,
    ActorResolution,
    AuditOutboxEntry,
    AuditRecord,
    AuditResource,
    DeliveryState,
    EventType,
    Outcome,
    RedactedMetadata,
    chain_record,
    compute_digest,
    outbox_entry,
)
from eaag_domain.errors import InvalidValue
from eaag_domain.governance import Scope
from eaag_domain.values import WorkspaceId


class AuditDomainTests(unittest.TestCase):
    def test_valid_event_construction_and_immutability(self):
        value = event()
        self.assertEqual(value.audit_event_id, "audit-event-1")
        self.assertEqual(value.event_type, EventType.MEMBERSHIP_CHANGE)
        with self.assertRaises(FrozenInstanceError):
            value.action = "other"
        with self.assertRaises(FrozenInstanceError):
            value.redacted_metadata.changed_field_names = ()

    def test_required_fields_and_identifiers_validated(self):
        base = event()
        for changes in (
            {"audit_event_id": "Bad"},
            {"action": ""},
            {"action": "Action"},
            {"reason_code": None},
            {"schema_version": "v2"},
            {"occurred_at": datetime(2026, 1, 1)},
            {"occurred_at": datetime(2026, 1, 1, tzinfo=timezone(timedelta(hours=2)))},
        ):
            with self.subTest(changes=tuple(changes)), self.assertRaises(InvalidValue):
                replace(base, **changes)

    def test_event_type_and_outcome_are_closed_enumerations(self):
        base = event()
        for changes in ({"event_type": "arbitrary"}, {"outcome": "maybe"}):
            with self.assertRaises(InvalidValue):
                replace(base, **changes)

    def test_authenticated_requires_principal(self):
        with self.assertRaises(InvalidValue):
            event(principal=None)

    def test_unresolved_restricted_to_authentication_denied(self):
        for outcome, event_type in (
            (Outcome.SUCCEEDED, EventType.AUTHENTICATION),
            (Outcome.DENIED, EventType.MEMBERSHIP_CHANGE),
        ):
            with (
                self.subTest(outcome=outcome, event_type=event_type),
                self.assertRaises(InvalidValue),
            ):
                event(
                    event_type=event_type,
                    outcome=outcome,
                    principal=None,
                    actor_resolution=ActorResolution.UNRESOLVED,
                )
        for outcome in (Outcome.DENIED, Outcome.FAILED):
            value = event(
                event_type=EventType.AUTHENTICATION,
                outcome=outcome,
                principal=None,
                actor_resolution=ActorResolution.UNRESOLVED,
            )
            self.assertIsNone(value.principal)

    def test_unresolved_cannot_claim_principal(self):
        with self.assertRaises(InvalidValue):
            event(
                event_type=EventType.AUTHENTICATION,
                outcome=Outcome.DENIED,
                actor_resolution=ActorResolution.UNRESOLVED,
            )

    def test_workspace_scope_requires_owning_organization(self):
        with self.assertRaises(InvalidValue):
            event(scope=Scope("workspace", None, WorkspaceId("ws-a")))

    def test_foreign_workspace_and_platform_scopes_preserved(self):
        scope = Scope("workspace", ORG_SCOPE.organization_id, WorkspaceId("ws-a"))
        self.assertEqual(event(scope=scope).scope.workspace_id.value, "ws-a")
        self.assertEqual(event(scope=Scope("platform")).scope.kind, "platform")

    def test_redacted_metadata_is_bounded_and_allowlisted(self):
        base = event()
        for factory in (
            lambda: RedactedMetadata(changed_field_names=("a", "a")),
            lambda: RedactedMetadata(changed_field_names=("Bad",)),
            lambda: RedactedMetadata(attempt_id="Bad"),
        ):
            with self.subTest(factory=factory), self.assertRaises(InvalidValue):
                replace(base, redacted_metadata=factory())

    def test_sensitive_canary_is_rejected(self):
        for changes in (
            {"action": SENSITIVE_CANARY},
            {"reason_code": "saw-" + SENSITIVE_CANARY},
            {"classification": SENSITIVE_CANARY},
            {"resource": AuditResource("resource-1", SENSITIVE_CANARY)},
        ):
            with self.subTest(changes=tuple(changes)), self.assertRaises(InvalidValue):
                replace(event(), **changes)

    def test_secret_shapes_do_not_enter_typed_fields(self):
        # Identifiers and typed metadata reject non-canonical shapes; no free-form dict exists.
        with self.assertRaises(InvalidValue):
            replace(event(), action="Password=secret")
        with self.assertRaises(InvalidValue):
            RedactedMetadata(destination_id="Bearer tok_abcDEF123")

    def test_integrity_digest_and_chain(self):
        first = chain_record(event(), 1, None)
        self.assertEqual(first.integrity_digest, compute_digest(first.event))
        second = chain_record(event("audit-event-2"), 2, first.integrity_digest)
        self.assertEqual(second.previous_digest, first.integrity_digest)
        with self.assertRaises(InvalidValue):
            AuditRecord(event(), 1, None, "0" * 64)
        with self.assertRaises(InvalidValue):
            AuditRecord(event(), 0, None, compute_digest(event()))
        with self.assertRaises(InvalidValue):
            AuditRecord(event(), 1, "bad", compute_digest(event()))

    def test_self_referential_chain_rejected(self):
        digest = compute_digest(event())
        with self.assertRaises(InvalidValue):
            AuditRecord(event(), 1, digest, digest)

    def test_outbox_entry_state_invariants(self):
        record = chain_record(event(), 1, None)
        entry = outbox_entry(record)
        self.assertEqual(entry.delivery_state, DeliveryState.PENDING)
        self.assertEqual(entry.attempts, 0)
        with self.assertRaises(InvalidValue):
            AuditOutboxEntry(record, DeliveryState.CLAIMED)
        with self.assertRaises(InvalidValue):
            AuditOutboxEntry(record, DeliveryState.PENDING, -1)
        with self.assertRaises(InvalidValue):
            AuditOutboxEntry(record, DeliveryState.PENDING, 0, None, AT)

    def test_deterministic_canonical_bytes(self):
        a, b = event(), event()
        self.assertEqual(compute_digest(a), compute_digest(b))
        self.assertNotEqual(compute_digest(a), compute_digest(replace(b, reason_code="other")))

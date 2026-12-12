"""Record-local reconstruction and quarantine-only use case; no DB or transport effects."""

import copy
import unittest
from contextlib import nullcontext
from dataclasses import replace
from unittest.mock import MagicMock, patch

from audit_fixtures import AT, ORG_A, event, fixture, issue
from eaag_application.audit.isolation import IntegrityIsolationService
from eaag_application.audit.ports import (
    AuditCandidateIdentity,
    PersistedIntegrityFailure,
    ReconstructedAuditCandidate,
)
from eaag_application.audit.service import DeliveryWorker, IntegrityVerifier
from eaag_domain.audit import compute_digest
from eaag_domain.errors import AuthorizationDenied, DependencyUnavailable, InvalidValue
from eaag_domain.values import OrganizationId
from eaag_persistence.audit import PostgresAuditStore
from eaag_persistence.audit_reconstruction import decode_pending_candidates, reconstruct_record


def pending_row(event_id="event-a", sequence=1, **changes):
    value = event(event_id)
    payload = {
        "audit_event_id": event_id,
        "sequence": sequence,
        "schema_version": value.schema_version,
        "event_type": value.event_type.value,
        "occurred_at": AT.isoformat(),
        "principal_id": value.principal.principal_id,
        "principal_type": value.principal.principal_type.value,
        "scope_type": "organization",
        "organization_id": ORG_A.value,
        "workspace_id": None,
        "action": value.action,
        "resource_id": value.resource.resource_id,
        "resource_kind": value.resource.kind,
        "resource_revision": value.resource.revision,
        "outcome": value.outcome.value,
        "reason_code": value.reason_code,
        "request_id": value.request_id,
        "correlation_id": value.correlation_id,
        "execution_id": value.execution_id,
        "policy_decision_id": value.policy_decision_id,
        "classification": value.classification,
        "changed_field_names": list(value.redacted_metadata.changed_field_names),
        "attempt_id": value.redacted_metadata.attempt_id,
        "destination_id": value.redacted_metadata.destination_id,
        "actor_resolution": value.actor_resolution.value,
        "previous_digest": None,
        "integrity_digest": compute_digest(value),
    }
    payload.update(changes)
    return {
        "event_payload": payload,
        "delivery_state": "pending",
        "attempts": 0,
        "claimed_at": None,
        "claim_expires_at": None,
        "last_error_reason": None,
    }


class IsolationStore:
    """Explicit fake; reports no real database durability."""

    def __init__(self, rows):
        self.organization_id = ORG_A
        self.rows = rows
        self.quarantined = []
        self.results = []

    def pending_candidates(self, limit):
        return decode_pending_candidates(self.rows, self.organization_id, limit)

    def quarantine_invalid(self, candidate):
        result = self.results.pop(0) if self.results else True
        if isinstance(result, Exception):
            raise result
        if result is True:
            self.quarantined.append(candidate.identity.audit_event_id)
        return result


class AuditIntegrityIsolationTests(unittest.TestCase):
    def test_strict_pending_and_versioned_committed_errors_remain_distinct(self):
        row = pending_row(integrity_digest="0" * 64)
        store = PostgresAuditStore(MagicMock(), ORG_A, reader=MagicMock())
        with patch.object(store, "_pending_rows", return_value=[row]):
            with self.assertRaisesRegex(InvalidValue, "audit-integrity-mismatch"):
                store.pending(1)
        connection = MagicMock()
        connection.execute.return_value.mappings.return_value.one_or_none.return_value = row[
            "event_payload"
        ]
        with patch.object(store, "transaction", return_value=nullcontext(connection)):
            with self.assertRaisesRegex(DependencyUnavailable, "Audit readback reconstruction"):
                store.committed("event-a")

    def test_strict_historical_reconstruction_reproduces_digest_failure(self):
        with self.assertRaisesRegex(InvalidValue, "audit-integrity-mismatch"):
            reconstruct_record(pending_row(integrity_digest="0" * 64)["event_payload"])

    def test_digest_failure_is_record_local_and_sequence_gaps_are_valid(self):
        rows = [
            pending_row(),
            pending_row("event-b", 4, integrity_digest="0" * 64),
            pending_row("event-c", 9),
        ]
        a, b, c = decode_pending_candidates(rows, ORG_A, 3)
        self.assertIsInstance(a, ReconstructedAuditCandidate)
        self.assertEqual(b.failure, PersistedIntegrityFailure.DIGEST_MISMATCH)
        self.assertIsInstance(c, ReconstructedAuditCandidate)
        self.assertEqual([x.identity.sequence for x in (a, b, c)], [1, 4, 9])

    def test_independent_record_does_not_assert_chain_validity(self):
        row = pending_row(previous_digest="f" * 64)
        (candidate,) = decode_pending_candidates([row], ORG_A, 1)
        self.assertIsInstance(candidate, ReconstructedAuditCandidate)
        self.assertEqual(candidate.entry.record.previous_digest, "f" * 64)
        report = IntegrityIsolationService(IsolationStore([row])).run()
        self.assertEqual(report.individually_valid_withheld, 1)

    def test_invalid_structure_is_sanitized_without_payload(self):
        row = pending_row(resource_kind="synthetic-audit-secret-canary")
        (candidate,) = decode_pending_candidates([row], ORG_A, 1)
        self.assertEqual(candidate.failure, PersistedIntegrityFailure.INVALID_STRUCTURE)
        self.assertNotIn("synthetic-audit-secret-canary", repr(candidate))
        self.assertFalse(hasattr(candidate, "entry"))

    def test_malformed_content_does_not_get_lossily_normalized(self):
        cases = [
            {"occurred_at": "2026-01-01T12:00:00"},
            {"changed_field_names": "status"},
            {"changed_field_names": ["status", "status"]},
            {"principal_id": None},
            {"resource_id": None},
            {"resource_kind": "bad\x1fkind"},
            {"event_type": "not-known"},
            {"integrity_digest": "bad"},
            {"previous_digest": "bad"},
            {"schema_version": []},
        ]
        for changes in cases:
            with self.subTest(field=next(iter(changes))):
                (candidate,) = decode_pending_candidates([pending_row(**changes)], ORG_A, 1)
                self.assertEqual(candidate.failure, PersistedIntegrityFailure.INVALID_STRUCTURE)

    def test_unknown_schema_is_not_quarantined_as_corruption(self):
        store = IsolationStore(
            [
                pending_row(integrity_digest="0" * 64),
                pending_row("event-b", 2, schema_version="v-next"),
            ]
        )
        with self.assertRaisesRegex(DependencyUnavailable, "Unsupported audit representation"):
            IntegrityIsolationService(store).run()
        self.assertEqual(store.quarantined, [])

    def test_missing_or_foreign_scope_aborts_before_mutations(self):
        for changes in (
            {"organization_id": "foreign"},
            {"organization_id": None},
            {"scope_type": "workspace"},
            {"workspace_id": "ws-a"},
        ):
            store = IsolationStore(
                [
                    pending_row(integrity_digest="0" * 64),
                    pending_row("event-b", 2, **changes),
                ]
            )
            with (
                self.subTest(field=next(iter(changes))),
                self.assertRaises(AuthorizationDenied),
            ):
                IntegrityIsolationService(store).run()
            self.assertEqual(store.quarantined, [])

    def test_bad_relational_identity_is_not_quarantined(self):
        for changes in (
            {"audit_event_id": None},
            {"audit_event_id": "Bad"},
            {"sequence": True},
            {"sequence": 0},
        ):
            row = pending_row()
            row["event_payload"].update(changes)
            with self.subTest(changes=changes), self.assertRaises(AuthorizationDenied):
                decode_pending_candidates([row], ORG_A, 1)

    def test_projection_and_delivery_state_failures_are_not_record_failures(self):
        row = pending_row()
        del row["event_payload"]["action"]
        cases = [row]
        row = pending_row()
        row["event_payload"]["unknown"] = "value"
        cases.append(row)
        for changes in (
            {"delivery_state": "claimed"},
            {"attempts": True},
            {"claimed_at": AT},
            {"last_error_reason": "unexpected"},
        ):
            cases.append({**pending_row(), **changes})
        for i, row in enumerate(cases):
            with self.subTest(case=i), self.assertRaises(DependencyUnavailable):
                decode_pending_candidates([row], ORG_A, 1)

    def test_limit_and_order_rejected(self):
        for limit in (False, 0, 257):
            with self.assertRaises(InvalidValue):
                decode_pending_candidates([], ORG_A, limit)
            with self.assertRaises(InvalidValue):
                IntegrityIsolationService(IsolationStore([]), batch_limit=limit)
        with self.assertRaises(DependencyUnavailable):
            decode_pending_candidates([pending_row(), pending_row("event-b", 2)], ORG_A, 1)
        for rows in (
            [pending_row(), pending_row("event-b", 1)],
            [pending_row(), pending_row("event-a", 2)],
        ):
            with self.assertRaises(DependencyUnavailable):
                decode_pending_candidates(rows, ORG_A, 2)

    def test_unexpected_error_is_not_converted_to_record_corruption(self):
        with (
            patch(
                "eaag_persistence.audit_reconstruction.compute_digest",
                side_effect=RuntimeError("failure"),
            ),
            self.assertRaises(RuntimeError),
        ):
            decode_pending_candidates([pending_row()], ORG_A, 1)

    def test_isolation_is_bounded_and_preserves_input(self):
        rows = [
            pending_row(),
            pending_row("event-b", 2, integrity_digest="0" * 64),
            pending_row("event-c", 3, previous_digest="0" * 64),
        ]
        before = copy.deepcopy(rows)
        store = IsolationStore(rows)
        report = IntegrityIsolationService(store).run()
        self.assertEqual(
            (report.examined, report.quarantined, report.individually_valid_withheld), (3, 1, 2)
        )
        self.assertEqual(store.quarantined, ["event-b"])
        self.assertEqual(rows, before)

    def test_failed_or_nonboolean_quarantine_stops_without_success_report(self):
        for response in (False, 1, None):
            store = IsolationStore(
                [
                    pending_row(integrity_digest="0" * 64),
                    pending_row("event-b", 2, integrity_digest="0" * 64),
                ]
            )
            store.results = [response, True]
            with (
                self.subTest(response=response),
                self.assertRaisesRegex(DependencyUnavailable, "not established"),
            ):
                IntegrityIsolationService(store).run()
            self.assertEqual(store.quarantined, [])
            self.assertEqual(store.results, [True])

    def test_later_failure_preserves_earlier_independent_success(self):
        store = IsolationStore(
            [
                pending_row(integrity_digest="0" * 64),
                pending_row("event-b", 2, integrity_digest="0" * 64),
            ]
        )
        store.results = [True, DependencyUnavailable("synthetic-storage-failure")]
        with self.assertRaisesRegex(DependencyUnavailable, "synthetic-storage-failure"):
            IntegrityIsolationService(store).run()
        self.assertEqual(store.quarantined, ["event-a"])

    def test_forged_foreign_candidate_is_rejected_by_service_before_effects(self):
        store = IsolationStore([])
        (good,) = decode_pending_candidates([pending_row(integrity_digest="0" * 64)], ORG_A, 1)
        foreign = replace(
            good, identity=AuditCandidateIdentity(OrganizationId("other"), "event-b", 2)
        )
        with (
            patch.object(store, "pending_candidates", return_value=(good, foreign)),
            self.assertRaises(AuthorizationDenied),
        ):
            IntegrityIsolationService(store).run()
        self.assertEqual(store.quarantined, [])

    def test_scope_change_after_composition_fails_closed(self):
        store = IsolationStore([])
        service = IntegrityIsolationService(store)
        store.organization_id = OrganizationId("other")
        with self.assertRaises(AuthorizationDenied):
            service.run()

    def test_legacy_delivery_cannot_use_concrete_persisted_isolation_port(self):
        store = IsolationStore([pending_row()])
        transport, clock, references = (MagicMock() for _ in range(3))
        worker = DeliveryWorker(store, transport, IntegrityVerifier(), clock, references)
        with self.assertRaisesRegex(DependencyUnavailable, "delivery eligibility requires review"):
            worker.run()
        transport.send.assert_not_called()
        clock.now.assert_not_called()
        self.assertEqual(store.quarantined, [])

    def test_historical_synthetic_delivery_still_works(self):
        f = fixture()
        issue(f)
        self.assertEqual(f.worker.run().delivered, 1)
        self.assertEqual(len(f.transport.sent), 1)

    def test_empty_batch_reports_no_effects(self):
        result = IntegrityIsolationService(IsolationStore([])).run()
        self.assertEqual(
            (result.examined, result.quarantined, result.individually_valid_withheld), (0, 0, 0)
        )

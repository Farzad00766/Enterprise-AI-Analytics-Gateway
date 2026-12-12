import re
import runpy
import unittest
from contextlib import contextmanager
from datetime import timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from audit_fixtures import AT, ORG_A, event
from eaag_application.audit.ports import (
    AdmissionStatus,
    PersistedIntegrityFailure,
    ScopedDeliveryDecision,
    ScopedDeliveryStatus,
    VerifiedDeliveryClaim,
)
from eaag_application.audit.scoped_delivery import ScopedIntegrityDeliveryWorker
from eaag_application.testing.audit import (
    FixedAuditClock,
    SyntheticAuditReferences,
    SyntheticTransport,
)
from eaag_domain.audit import AuditRecord, DeliveryState
from eaag_domain.errors import AuthorizationDenied, DependencyUnavailable
from eaag_persistence.audit import PostgresAuditStore
from eaag_persistence.audit_history import assess_history
from eaag_persistence.audit_reconstruction import decode_persisted_record
from test_audit_reconstruction_v2 import v2_payload
from test_audit_versioning import dual

SQL = Path("infrastructure/database/migrations/versions/s072_001_audit_attribution.sql")
TYPES = {
    "varchar": "character varying",
    "char": "character",
    "timestamptz": "timestamp with time zone",
    "int": "integer",
}


def arguments(clause, *, declaration=False):
    # Split only top-level commas, preserving numeric/type modifiers.
    parts = re.split(r",\s*(?![^()]*\))", " ".join(clause.split()))
    if declaration:
        parts = [part.split(maxsplit=1)[1] for part in parts]
    return tuple(
        TYPES.get(kind, kind)
        for part in parts
        if (kind := re.sub(r"\s*\([^()]*\)$", "", part.strip()))
    )


class CandidateAuditMigrationTests(unittest.TestCase):
    def test_candidate_migration_is_forward_only_and_requires_exact_offline_guard(self):
        module = runpy.run_path(str(SQL.with_suffix(".py")))
        upgrade = module["upgrade"]
        namespace = upgrade.__globals__
        operation = Mock()
        with patch.dict(
            namespace,
            {"context": SimpleNamespace(config=SimpleNamespace(attributes={})), "op": operation},
        ):
            with self.assertRaises(AuthorizationDenied):
                upgrade()
        operation.get_bind.assert_not_called()
        with patch.dict(
            namespace,
            {
                "context": SimpleNamespace(
                    config=SimpleNamespace(
                        attributes={"audit_attribution_validation": "slice072-v1"}
                    )
                ),
                "op": operation,
            },
        ):
            operation.get_bind.return_value.execute.return_value.scalar_one.return_value = "wrong"
            with self.assertRaises(AuthorizationDenied):
                upgrade()
        self.assertEqual(operation.get_bind.return_value.execute.call_count, 1)
        with self.assertRaises(AuthorizationDenied):
            module["downgrade"]()

    def test_function_signatures_match_acl_references_and_nested_argument_types(self):
        source = SQL.read_text(encoding="utf-8")
        # Candidate declaration grammar admits type modifiers but no expressions or defaults.
        params = r"((?:[^()]|\([^()]*\))*)"
        declarations = dict(re.findall(r"CREATE FUNCTION (audit\.\w+)\(" + params + r"\)", source))
        references = re.findall(
            r"(?:GRANT EXECUTE ON|REVOKE ALL ON|ALTER) FUNCTION (audit\.\w+)\(" + params + r"\)",
            source,
        )
        signatures = {name: arguments(raw, declaration=True) for name, raw in declarations.items()}
        for name, raw in references:
            expected = signatures[name] if name != "audit.integrity_lock" else ("text",)
            self.assertEqual(arguments(raw), expected, name)
        self.assertEqual({name for name, _ in references if name in signatures}, set(signatures))
        self.assertEqual(len(signatures["audit.protected_append_v2"]), 27)
        wrapper = declarations["audit.protected_append_v2"]
        kinds = dict(
            zip(
                [part.strip().split()[0] for part in wrapper.split(",")],
                signatures["audit.protected_append_v2"],
                strict=True,
            )
        )
        nested = re.search(r"FROM audit\.append_event_v2\((.*?)\);", source, re.S)[1]
        self.assertEqual(
            tuple(kinds[arg.strip()] for arg in nested.split(",")),
            signatures["audit.append_event_v2"],
        )

    def test_bounded_ownership_and_integrity_capability_roles(self):
        source = SQL.read_text(encoding="utf-8")
        scoped = source.split("CREATE POLICY audit_workspace_owner_read", 1)[1].split(";", 1)[0]
        self.assertIn("FOR SELECT TO eaag_s06_audit_reader", scoped)
        self.assertIn(
            "organization_id=nullif(current_setting('eaag.organization_id',true),'')", scoped
        )
        self.assertIn(
            "GRANT SELECT(organization_id,workspace_id) ON organization.workspaces", source
        )
        self.assertIn(
            "GRANT EXECUTE ON FUNCTION audit.integrity_lock(text) TO eaag_s06_audit_writer", source
        )
        self.assertNotIn("FROM audit.integrity_blocks", source)
        self.assertEqual(len(re.findall(r"SECURITY DEFINER SET search_path=pg_catalog", source)), 4)


def legacy_payload():
    legacy = event("older")
    payload = v2_payload(dual())
    payload.update(
        audit_event_id=legacy.audit_event_id,
        schema_version=legacy.schema_version,
        sequence=4,
        event_type=legacy.event_type.value,
        principal_id=legacy.principal.principal_id,
        principal_type=legacy.principal.principal_type.value,
        scope_type="organization",
        workspace_id=None,
        action=legacy.action,
        outcome=legacy.outcome.value,
        reason_code=legacy.reason_code,
        request_id=legacy.request_id,
        correlation_id=legacy.correlation_id,
        classification=legacy.classification,
        resource_id=legacy.resource.resource_id,
        resource_kind=legacy.resource.kind,
        resource_revision=legacy.resource.revision,
        policy_decision_id=legacy.policy_decision_id,
        execution_id=legacy.execution_id,
        changed_field_names=list(legacy.redacted_metadata.changed_field_names),
        attempt_id=legacy.redacted_metadata.attempt_id,
        destination_id=legacy.redacted_metadata.destination_id,
    )
    from eaag_domain.audit import compute_digest

    payload["integrity_digest"] = compute_digest(legacy)
    for key in (
        "initiating_principal_id",
        "initiating_principal_type",
        "executing_principal_id",
        "executing_principal_type",
    ):
        payload[key] = None
    return payload


class AuditProjectionCompatibilityTests(unittest.TestCase):
    def test_relational_and_json_timestamps_reconstruct_both_versions(self):
        for payload in (legacy_payload(), v2_payload(dual())):
            json_record = decode_persisted_record(payload, ORG_A)
            self.assertIsInstance(json_record, AuditRecord)
            offset = timezone(timedelta(hours=3))
            self.assertEqual(
                decode_persisted_record({**payload, "occurred_at": AT.astimezone(offset)}, ORG_A),
                json_record,
            )
            self.assertEqual(json_record.integrity_digest, payload["integrity_digest"])
            for bad in (AT.replace(tzinfo=None), "2026-01-01", "2026-01-01T00:00:00.1234567Z"):
                result = decode_persisted_record({**payload, "occurred_at": bad}, ORG_A)
                self.assertIs(result.failure, PersistedIntegrityFailure.INVALID_STRUCTURE)

    def test_mixed_history_delivers_exact_workspace_through_scoped_worker(self):
        first = legacy_payload()
        second = v2_payload(dual())
        second["previous_digest"] = first["integrity_digest"]
        rows = [
            {
                "event_payload": item,
                "delivery_state": state,
                "attempts": tries,
                "last_error_reason": None,
            }
            for item, state, tries in ((first, "acked", 1), (second, "pending", 0))
        ]
        result = assess_history(lambda after, limit: rows, ORG_A)
        self.assertIsNone(result.fault)
        self.assertIs(result.earliest.state, DeliveryState.PENDING)
        claim = VerifiedDeliveryClaim(result.earliest.record, "delivery-attempt-1")
        acknowledgments = []
        store = SimpleNamespace(
            organization_id=ORG_A,
            recover_stale=lambda now: 0,
            claim_verified_next=lambda attempt, ttl: ScopedDeliveryDecision(
                ScopedDeliveryStatus.CLAIMED, claim
            ),
            authorize_claimed=lambda offered: ScopedDeliveryDecision(
                ScopedDeliveryStatus.AUTHORIZED, offered
            ),
            acknowledge=lambda event_id, nonce: not acknowledgments.append((event_id, nonce)),
        )
        transport = SyntheticTransport()
        worker = ScopedIntegrityDeliveryWorker(
            store, transport, FixedAuditClock(AT), SyntheticAuditReferences(), batch_limit=1
        )
        self.assertEqual(worker.run().delivered, 1)
        self.assertEqual(transport.sent, [dual()])
        self.assertEqual(acknowledgments, [(dual().audit_event_id, "delivery-attempt-1")])


class DurableAdmissionContractTests(unittest.TestCase):
    def test_protected_append_commits_before_independent_exact_confirmation(self):
        store = PostgresAuditStore(object(), ORG_A, reader=object())
        versioned = dual()
        calls = []

        def execute(statement, parameters):
            operation = str(statement)
            calls.append(operation.split("(")[0])
            return SimpleNamespace(
                scalar_one=lambda: None,
                one_or_none=lambda: SimpleNamespace(
                    accepted_sequence=5,
                    accepted_previous_digest=None,
                ),
            )

        @contextmanager
        def transaction():
            calls.append("begin")
            yield SimpleNamespace(in_transaction=lambda: True, execute=execute)
            calls.append("commit")

        def confirm(event_id):
            calls.append("restricted-read")
            self.assertEqual(event_id, versioned.audit_event_id)
            return decode_persisted_record(v2_payload(versioned), ORG_A)

        with (
            patch.object(store, "transaction", transaction),
            patch.object(store, "committed", confirm),
        ):
            self.assertIs(store.admit(versioned), AdmissionStatus.CONFIRMED)
            self.assertEqual(
                calls,
                [
                    "begin",
                    "SELECT audit.append_head",
                    "SELECT * FROM audit.protected_append_v2",
                    "commit",
                    "restricted-read",
                ],
            )
            calls.clear()
            self.assertIs(store.terminal(versioned), AdmissionStatus.CONFIRMED)
            self.assertIn("SELECT * FROM audit.append_event_v2", calls)

    def test_ambiguous_transaction_and_known_block_cannot_confirm(self):
        store = PostgresAuditStore(object(), ORG_A, reader=object())
        with patch.object(store, "_append_v2", side_effect=DependencyUnavailable("fixture")):
            self.assertIs(store.admit(dual()), AdmissionStatus.UNCONFIRMED)
        with (
            patch.object(store, "_append_v2", return_value=None),
            patch.object(store, "committed") as readback,
        ):
            self.assertIs(store.admit(dual()), AdmissionStatus.BLOCKED)
        readback.assert_not_called()

"""Versioned dual-actor Audit contract and canonical-byte preservation tests (offline)."""

import unittest
from hashlib import sha256

from audit_fixtures import ALICE, AT, event
from eaag_domain.audit import (
    SCHEMA_VERSION_V2,
    ActorResolution,
    ActorRole,
    AuditActor,
    AuditResource,
    DualActorAuditEvent,
    EventType,
    Outcome,
    canonical_bytes,
    canonical_bytes_v2,
    chain_record,
    compute_digest,
    compute_digest_v2,
    versioned_canonical_bytes,
    versioned_compute_digest,
)
from eaag_domain.errors import InvalidValue
from eaag_domain.governance import Scope
from eaag_domain.values import OrganizationId, PrincipalReference, PrincipalType, WorkspaceId

ORG = OrganizationId("org-a")
WS = WorkspaceId("ws-a")
ORG_SCOPE = Scope("organization", ORG)
WS_SCOPE = Scope("workspace", ORG, WS)
WORKLOAD = PrincipalReference("workload-1", PrincipalType.RUNTIME_IDENTITY)
BOB = PrincipalReference("bob", PrincipalType.HUMAN_USER)


def initiator(principal=ALICE):
    return AuditActor(ActorRole.INITIATOR, principal, ActorResolution.AUTHENTICATED)


def executor(principal=WORKLOAD):
    return AuditActor(ActorRole.EXECUTOR, principal, ActorResolution.AUTHENTICATED)


def dual(**changes):
    defaults = dict(
        audit_event_id="dual-event-1",
        event_type=EventType.SECRET_ACCESS,
        occurred_at=AT,
        scope=WS_SCOPE,
        action="secret.source-read.redeem",
        outcome=Outcome.SUCCEEDED,
        reason_code="handle-redeem-intent",
        request_id="request-1",
        correlation_id="correlation-1",
        classification="security",
        initiator=initiator(),
        executor=executor(),
        resource=AuditResource("source-1", "synthetic-read-only-source", "v1"),
    )
    defaults.update(changes)
    return DualActorAuditEvent(**defaults)


class AuditVersioningTests(unittest.TestCase):
    def test_historical_v1alpha1_canonical_bytes_are_preserved(self):
        value = event()
        before = canonical_bytes(value)
        self.assertEqual(versioned_canonical_bytes(value), before)
        self.assertEqual(sha256(before).hexdigest(), compute_digest(value))
        self.assertEqual(versioned_compute_digest(value), compute_digest(value))

    def test_historical_digest_is_unchanged_by_new_implementation(self):
        value = event()
        self.assertEqual(compute_digest(value), versioned_compute_digest(value))
        self.assertEqual(chain_record(value, 1, None).integrity_digest, compute_digest(value))

    def test_dual_actor_event_constructs_with_distinct_actors(self):
        value = dual()
        self.assertEqual(value.schema_version, SCHEMA_VERSION_V2)
        self.assertEqual(value.initiator.principal, ALICE)
        self.assertEqual(value.executor.principal, WORKLOAD)
        self.assertEqual(value.scope, WS_SCOPE)

    def test_missing_or_wrong_role_actor_rejected(self):
        for init, exe in (
            (executor(), executor()),  # initiator role missing
            (initiator(), initiator()),  # executor role missing
        ):
            with self.assertRaises(InvalidValue):
                dual(initiator=init, executor=exe)

    def test_same_principal_for_both_actors_rejected(self):
        with self.assertRaises(InvalidValue):
            dual(executor=AuditActor(ActorRole.EXECUTOR, ALICE, ActorResolution.AUTHENTICATED))

    def test_unresolved_actor_not_representable_as_dual_actor(self):
        with self.assertRaises(InvalidValue):
            AuditActor(ActorRole.INITIATOR, ALICE, ActorResolution.UNRESOLVED)

    def test_malformed_principal_reference_rejected(self):
        with self.assertRaises(InvalidValue):
            dual(
                executor=AuditActor(
                    ActorRole.EXECUTOR,
                    PrincipalReference("Bad", PrincipalType.RUNTIME_IDENTITY),
                    ActorResolution.AUTHENTICATED,
                )
            )

    def test_unsupported_schema_version_rejected(self):
        with self.assertRaises(InvalidValue):
            dual(schema_version="v9")

    def test_workspace_scope_requires_workspace_and_organization(self):
        with self.assertRaises(InvalidValue):
            dual(scope=Scope("workspace", ORG, None))  # type: ignore[arg-type]
        with self.assertRaises(InvalidValue):
            dual(scope=Scope("workspace", None, WS))  # type: ignore[arg-type]

    def test_organization_scope_forbids_workspace(self):
        with self.assertRaises(InvalidValue):
            dual(scope=Scope("organization", ORG, WS))  # type: ignore[arg-type]

    def test_platform_scope_rejected(self):
        with self.assertRaises(InvalidValue):
            dual(scope=Scope("platform"))

    def test_digest_changes_when_initiator_changes(self):
        self.assertNotEqual(
            compute_digest_v2(dual()),
            compute_digest_v2(dual(initiator=initiator(BOB))),
        )

    def test_digest_changes_when_executor_changes(self):
        other = PrincipalReference("workload-2", PrincipalType.RUNTIME_IDENTITY)
        self.assertNotEqual(
            compute_digest_v2(dual()),
            compute_digest_v2(dual(executor=executor(other))),
        )

    def test_digest_changes_when_workspace_changes(self):
        self.assertNotEqual(
            compute_digest_v2(dual()),
            compute_digest_v2(dual(scope=Scope("workspace", ORG, WorkspaceId("ws-b")))),
        )

    def test_digest_changes_between_organization_and_workspace(self):
        self.assertNotEqual(
            compute_digest_v2(dual(scope=ORG_SCOPE)),
            compute_digest_v2(dual(scope=WS_SCOPE)),
        )

    def test_secret_shapes_rejected_in_free_text(self):
        from eaag_domain.audit import SENSITIVE_CANARY

        with self.assertRaises(InvalidValue):
            dual(action=SENSITIVE_CANARY)

    def test_deterministic_canonical_bytes_v2(self):
        self.assertEqual(canonical_bytes_v2(dual()), canonical_bytes_v2(dual()))

    def test_versioned_digest_dispatch_is_consistent(self):
        v1 = event()
        v2 = dual()
        self.assertEqual(versioned_compute_digest(v1), compute_digest(v1))
        self.assertEqual(versioned_compute_digest(v2), compute_digest_v2(v2))

    def test_chain_record_accepts_both_versions(self):
        v1 = chain_record(event(), 1, None)
        v2 = chain_record(dual(), 2, v1.integrity_digest)
        self.assertEqual(v2.previous_digest, v1.integrity_digest)
        self.assertEqual(v2.integrity_digest, compute_digest_v2(v2.event))

    def test_invalid_new_version_digest_rejected(self):
        value = dual()
        from eaag_domain.audit import AuditRecord

        with self.assertRaises(InvalidValue):
            AuditRecord(value, 1, None, "0" * 64)

    def test_mixed_version_chain_is_valid(self):
        first = chain_record(event(), 1, None)
        second = chain_record(dual(), 2, first.integrity_digest)
        third = chain_record(event(event_id="audit-event-2"), 3, second.integrity_digest)
        self.assertEqual(third.previous_digest, second.integrity_digest)


class AuditWorkspaceScopeTests(unittest.TestCase):
    def test_organization_event_is_organization_scoped(self):
        value = dual(scope=ORG_SCOPE)
        self.assertEqual(value.scope, ORG_SCOPE)
        self.assertIsNone(value.scope.workspace_id)

    def test_workspace_event_keeps_owning_organization(self):
        value = dual()
        self.assertEqual(value.scope.organization_id, ORG)
        self.assertEqual(value.scope.workspace_id, WS)


if __name__ == "__main__":
    unittest.main()

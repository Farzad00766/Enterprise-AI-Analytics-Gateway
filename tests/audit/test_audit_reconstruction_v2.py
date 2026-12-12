"""Version-aware reconstruction of the v1alpha2 dual-actor representation (offline)."""

import unittest

from audit_fixtures import ALICE, AT, ORG_A
from eaag_application.audit.ports import PersistedIntegrityFailure
from eaag_domain.audit import (
    DualActorAuditEvent,
    compute_digest_v2,
)
from eaag_domain.errors import AuthorizationDenied
from eaag_domain.governance import Scope
from eaag_domain.values import OrganizationId, PrincipalReference, PrincipalType, WorkspaceId
from eaag_persistence.audit_reconstruction import decode_persisted_record
from test_audit_versioning import dual

WS = WorkspaceId("ws-a")
WORKLOAD = PrincipalReference("workload-1", PrincipalType.RUNTIME_IDENTITY)


def v2_payload(value: DualActorAuditEvent, *, org: OrganizationId = ORG_A):
    payload = {
        "audit_event_id": value.audit_event_id,
        "sequence": 5,
        "schema_version": value.schema_version,
        "event_type": value.event_type.value,
        "occurred_at": AT.isoformat(),
        "principal_id": None,
        "principal_type": None,
        "scope_type": value.scope.kind,
        "organization_id": org.value,
        "workspace_id": value.scope.workspace_id.value if value.scope.workspace_id else None,
        "action": value.action,
        "resource_id": value.resource.resource_id if value.resource else None,
        "resource_kind": value.resource.kind if value.resource else None,
        "resource_revision": value.resource.revision if value.resource else None,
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
        "actor_resolution": "authenticated",
        "initiating_principal_id": value.initiator.principal.principal_id,
        "initiating_principal_type": value.initiator.principal.principal_type.value,
        "executing_principal_id": value.executor.principal.principal_id,
        "executing_principal_type": value.executor.principal.principal_type.value,
        "previous_digest": None,
        "integrity_digest": compute_digest_v2(value),
    }
    return payload


class AuditReconstructionV2Tests(unittest.TestCase):
    def test_workspace_dual_actor_reconstructs_exactly(self):
        value = dual()
        record = decode_persisted_record(v2_payload(value), ORG_A)
        assert not hasattr(record, "failure")
        self.assertEqual(record.event, value)
        self.assertEqual(record.event.scope.organization_id, ORG_A)
        self.assertEqual(record.event.scope.workspace_id, WS)

    def test_organization_dual_actor_reconstructs(self):
        value = dual(scope=Scope("organization", ORG_A), audit_event_id="dual-org-1")
        record = decode_persisted_record(v2_payload(value), ORG_A)
        self.assertEqual(record.event.scope, Scope("organization", ORG_A))

    def test_workspace_event_is_not_downgraded_to_organization(self):
        value = dual()
        record = decode_persisted_record(v2_payload(value), ORG_A)
        self.assertEqual(record.event.scope.kind, "workspace")
        self.assertIsNotNone(record.event.scope.workspace_id)

    def test_digest_mismatch_classified_as_record_local(self):
        value = dual()
        payload = v2_payload(value)
        payload["integrity_digest"] = "0" * 64
        result = decode_persisted_record(payload, ORG_A)
        self.assertEqual(result.failure, PersistedIntegrityFailure.DIGEST_MISMATCH)

    def test_foreign_organization_identity_rejected(self):
        value = dual()
        with self.assertRaises(AuthorizationDenied):
            decode_persisted_record(v2_payload(value), OrganizationId("foreign"))

    def test_unknown_schema_is_unsupported_not_corrupt(self):
        value = dual()
        payload = v2_payload(value)
        payload["schema_version"] = "v-next"
        result = decode_persisted_record(payload, ORG_A)
        self.assertEqual(result.failure, PersistedIntegrityFailure.UNSUPPORTED_REPRESENTATION)

    def test_legacy_projection_cannot_decode_v2(self):
        value = dual()
        payload = v2_payload(value)
        for column in (
            "initiating_principal_id",
            "initiating_principal_type",
            "executing_principal_id",
            "executing_principal_type",
        ):
            payload.pop(column)
        result = decode_persisted_record(payload, ORG_A)
        self.assertEqual(result.failure, PersistedIntegrityFailure.UNSUPPORTED_REPRESENTATION)

    def test_v1alpha1_row_with_actor_columns_is_invalid(self):
        from audit_fixtures import event
        from eaag_domain.audit import compute_digest

        value = event()
        payload = {
            **{
                "audit_event_id": value.audit_event_id,
                "sequence": 3,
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
            },
            "initiating_principal_id": ALICE.principal_id,
            "initiating_principal_type": ALICE.principal_type.value,
            "executing_principal_id": WORKLOAD.principal_id,
            "executing_principal_type": WORKLOAD.principal_type.value,
        }
        result = decode_persisted_record(payload, ORG_A)
        self.assertEqual(result.failure, PersistedIntegrityFailure.INVALID_STRUCTURE)

    def test_same_dual_actor_principal_rejected(self):
        value = dual()
        payload = v2_payload(value)
        payload["executing_principal_id"] = payload["initiating_principal_id"]
        payload["executing_principal_type"] = payload["initiating_principal_type"]
        result = decode_persisted_record(payload, ORG_A)
        self.assertEqual(result.failure, PersistedIntegrityFailure.INVALID_STRUCTURE)

    def test_missing_actor_type_rejected(self):
        value = dual()
        payload = v2_payload(value)
        payload["executing_principal_type"] = None
        result = decode_persisted_record(payload, ORG_A)
        self.assertEqual(result.failure, PersistedIntegrityFailure.INVALID_STRUCTURE)


if __name__ == "__main__":
    unittest.main()

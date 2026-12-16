"""Canonical platform Audit participant on the accepted Identity SQL transaction.

No separate commits, engine creation, synthetic Audit or network on import.
Activation still requires verified provisioning and the fp004_001 migration.
"""

from eaag_domain.audit import (
    ActorResolution,
    AuditEvent,
    AuditRecord,
    EventType,
    Outcome,
    chain_record,
    compute_digest,
)
from eaag_domain.errors import AuthorizationDenied, DependencyUnavailable
from eaag_domain.governance import Scope
from eaag_domain.values import PrincipalReference, PrincipalType

from eaag_persistence.bootstrap import AtomicBootstrapTransaction
from eaag_persistence.fp004_target import FP004TargetVerifier
from eaag_persistence.identity import IdentityPostgresStore


def reconstruct_platform(rows):
    """Canonical domain reconstruction, sequence/link/digest validation before use."""
    records = []
    previous = None
    sequence = 0
    for row in rows:
        if (
            row["scope_type"] != "platform" or row["schema_version"] != "v1alpha1"
            or row["organization_id"] is not None or row["workspace_id"] is not None
            or row["changed_field_names"] != []
            or any(row[key] is not None for key in (
                "resource_id", "resource_kind", "resource_revision", "execution_id",
                "policy_decision_id", "attempt_id", "destination_id",
                "initiating_principal_id", "initiating_principal_type",
                "executing_principal_id", "executing_principal_type",
            ))
        ):
            raise DependencyUnavailable("Unsupported platform Audit representation")
        principal = None
        if row["principal_id"] is not None:
            principal = PrincipalReference(
                row["principal_id"], PrincipalType(row["principal_type"]),
            )
        event = AuditEvent(
            row["audit_event_id"], EventType(row["event_type"]), row["occurred_at"],
            Scope("platform"), row["action"], Outcome(row["outcome"]),
            row["reason_code"], row["request_id"], row["correlation_id"],
            row["classification"], ActorResolution(row["actor_resolution"]), principal=principal,
        )
        record = AuditRecord(
            event, row["sequence"], row["previous_digest"], row["integrity_digest"],
        )
        if record.sequence <= sequence or record.previous_digest != previous:
            raise DependencyUnavailable("Platform Audit chain unavailable")
        sequence, previous = record.sequence, record.integrity_digest
        records.append(record)
    return records


class CanonicalIdentityTransaction(AtomicBootstrapTransaction):
    def __init__(self, owner):
        super().__init__(owner.engine)
        self.owner = owner

    def verify_target(self):
        self.owner.verify()

    def disable(self, principal):
        protected = self.run(
            "SELECT principal_id FROM identity.installation WHERE singleton AND initialized"
        ).scalar_one_or_none()
        if protected == principal.reference.principal_id:
            raise AuthorizationDenied("Platform administrator replacement is unavailable")
        # Preserve the accepted database trigger as independent defense in depth.
        super().disable(principal)

    def stage_audit(self, event):
        if not self.owner.audit_available:
            return False
        event.__post_init__()
        if (
            event.scope != Scope("platform") or event.schema_version != "v1alpha1"
            or event.resource is not None or event.classification != "internal"
            or event.redacted_metadata.changed_field_names
            or event.redacted_metadata.attempt_id is not None
            or event.redacted_metadata.destination_id is not None
            or event.execution_id is not None or event.policy_decision_id is not None
        ):
            raise AuthorizationDenied("Platform Identity Audit required")
        # The same connection already holds the installation lock. Reconstruct
        # the entire bounded immutable partition before extending the chain.
        rows = self.run("SELECT * FROM audit.fp004_platform_history()").mappings().all()
        try:
            records = reconstruct_platform(rows)
        except Exception:
            raise DependencyUnavailable("Platform Audit integrity unavailable") from None
        previous = records[-1].integrity_digest if records else None
        accepted = self.run(
            "SELECT * FROM audit.fp004_append_identity("
            ":id,:type,:occurred,:principal,:principal_type,:action,:outcome,"
            ":reason,:request,:correlation,:resolution,:previous,:digest)",
            {
                "id": event.audit_event_id, "type": event.event_type.value,
                "occurred": event.occurred_at,
                "principal": event.principal.principal_id if event.principal else None,
                "principal_type": event.principal.principal_type.value if event.principal else None,
                "action": event.action, "outcome": event.outcome.value,
                "reason": event.reason_code, "request": event.request_id,
                "correlation": event.correlation_id, "resolution": event.actor_resolution.value,
                "previous": previous, "digest": compute_digest(event),
            },
        ).one()
        chain_record(event, accepted.accepted_sequence, accepted.accepted_previous_digest)
        return True


class CanonicalIdentityStore(IdentityPostgresStore):
    def __init__(self, engine, *, port):
        super().__init__(engine)
        self.verifier = FP004TargetVerifier(port)
        self.closed = False
        self.audit_available = True

    def verify(self):
        if self.closed:
            raise DependencyUnavailable("Identity closed")
        self.verifier.require_endpoint(self.engine.url)
        try:
            with self.engine.connect() as connection:
                self.verifier.verify_on(connection, require_platform_audit=True)
        except (AuthorizationDenied, DependencyUnavailable):
            raise
        except Exception:
            raise DependencyUnavailable("Identity target unavailable") from None

    def begin(self):
        if self.closed:
            raise DependencyUnavailable("Identity closed")
        return CanonicalIdentityTransaction(self)

    def runtime_ready(self):
        try:
            self.verify()
            return self.audit_available
        except Exception:
            return False

    def close(self):
        self.closed = True
        super().close()

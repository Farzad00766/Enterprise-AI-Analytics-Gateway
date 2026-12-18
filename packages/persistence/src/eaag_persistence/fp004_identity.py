"""Canonical platform Audit participant on the accepted Identity SQL transaction.

No separate commits, engine creation, synthetic Audit or network on import.
Activation still requires verified provisioning and the fp004_001 migration.
"""

from eaag_domain.audit import (
    chain_record,
    compute_digest,
)
from eaag_domain.errors import AuthorizationDenied, DependencyUnavailable
from eaag_domain.governance import Scope

from eaag_persistence.bootstrap import AtomicBootstrapTransaction
from eaag_persistence.fp004_target import FP004TargetVerifier
from eaag_persistence.identity import IdentityPostgresStore
from eaag_persistence.platform_audit import (
    reconstruct_platform_history as reconstruct_platform,
)
from eaag_persistence.platform_audit import require_identity_write
from eaag_persistence.platform_history import verify_platform_history_with_executor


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
        require_identity_write(event)
        if (
            event.scope != Scope("platform") or event.schema_version != "v1alpha1"
            or event.resource is not None or event.classification != "internal"
            or event.redacted_metadata.changed_field_names
            or event.redacted_metadata.attempt_id is not None
            or event.redacted_metadata.destination_id is not None
            or event.execution_id is not None or event.policy_decision_id is not None
        ):
            raise AuthorizationDenied("Platform Identity Audit required")
        digest = compute_digest(event)
        contract = getattr(self.owner, "audit_contract", "fp004-legacy")
        if contract == "fp005-bounded":
            previous = self._bounded_previous()
        elif contract == "fp004-legacy":
            # The original FP004 schema keeps its historical bounded full-history
            # contract. No FP004 compatibility path can select the FP005 API.
            rows = self.run("SELECT * FROM audit.fp004_platform_history()").mappings().all()
            try:
                records = reconstruct_platform(rows)
            except Exception:
                raise DependencyUnavailable("Platform Audit integrity unavailable") from None
            previous = records[-1].integrity_digest if records else None
        else:
            raise AuthorizationDenied("Unsupported Identity platform Audit contract")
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
                "previous": previous, "digest": digest,
            },
        ).one()
        chain_record(event, accepted.accepted_sequence, accepted.accepted_previous_digest)
        return True

    def _bounded_previous(self):
        try:
            lock = self.run(
                "SELECT head_sequence,head_digest FROM audit.fp005_platform_chain_lock()", {},
            ).mappings().one()
            checkpoint = verify_platform_history_with_executor(
                lambda statement, parameters: self.run(str(statement), parameters),
            )
        except (AuthorizationDenied, DependencyUnavailable):
            raise
        except Exception:
            raise DependencyUnavailable("Platform Audit integrity unavailable") from None
        if (
            checkpoint.last_sequence != (lock["head_sequence"] or 0)
            or checkpoint.last_digest != lock["head_digest"]
        ):
            raise DependencyUnavailable("Platform Audit chain unavailable")
        return checkpoint.last_digest


class CanonicalIdentityStore(IdentityPostgresStore):
    def __init__(
        self, engine, *, port, target="fp004", verifier=None, audit_contract=None,
    ):
        super().__init__(engine)
        if target not in {"fp004", "fp005"}:
            raise AuthorizationDenied("Unsupported canonical Identity target profile")
        expected_contract = "fp004-legacy" if target == "fp004" else "fp005-bounded"
        if audit_contract is not None and audit_contract != expected_contract:
            raise AuthorizationDenied("Canonical Identity Audit contract mismatch")
        self.target = target
        self.audit_contract = expected_contract
        if verifier is None:
            if target != "fp004":
                raise AuthorizationDenied("Explicit FP005 target verifier required")
            verifier = FP004TargetVerifier(port)
        self.verifier = verifier
        self.closed = False
        self.audit_available = True

    def verify(self):
        if self.closed:
            raise DependencyUnavailable("Identity closed")
        self.verifier.require_endpoint(self.engine.url)
        try:
            with self.engine.connect() as connection:
                if self.audit_contract == "fp005-bounded":
                    self.verifier.verify_on(
                        connection, require_management_capabilities=False,
                    )
                else:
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

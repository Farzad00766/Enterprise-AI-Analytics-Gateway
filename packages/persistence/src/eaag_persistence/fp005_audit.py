"""Canonical event/outbox participant on an S02 borrowed physical root.

No engine acquisition, transaction ownership, commit or delivery. Organization
appends reuse the canonical PostgresAuditStore method. Platform appends use a
new private, unactivated capability over the SAME canonical tables and digests.
"""

from eaag_domain.audit import (
    AuditEvent,
    AuditRecord,
    EventType,
    Outcome,
    RedactedMetadata,
    chain_record,
    compute_digest,
)
from eaag_domain.errors import AuthorizationDenied, DependencyUnavailable, InvalidValue
from eaag_domain.governance import Scope
from eaag_domain.values import PrincipalReference, identifier
from sqlalchemy import text

from eaag_persistence.audit import PostgresAuditStore
from eaag_persistence.fp005_resources import BorrowedResourceTransaction
from eaag_persistence.platform_audit import ORG_ACTIONS, WS_ACTIONS
from eaag_persistence.platform_audit import (
    reconstruct_platform_history as _reconstruct_platform_history,
)
from eaag_persistence.platform_history import verify_platform_history_with_executor

# Compatibility export: callers depend on identity with the canonical reader.
reconstruct_management_platform = _reconstruct_platform_history


class FP005AuditParticipant:
    # Reuse the canonical flattened SQL parameter mapping, not a second schema.
    _parameters = PostgresAuditStore._parameters

    def __init__(
        self, transaction: BorrowedResourceTransaction, scope: Scope,
        actor: PrincipalReference | None, correlation_id: str,
        resources: frozenset[str], clock,
    ):
        if not isinstance(transaction, BorrowedResourceTransaction) or not isinstance(scope, Scope):
            raise InvalidValue("Borrowed canonical Audit binding required")
        if scope.kind not in {"platform", "organization"}:
            raise AuthorizationDenied("Owning canonical Audit partition required")
        if actor is not None and not isinstance(actor, PrincipalReference):
            raise InvalidValue("Verified actor binding required")
        if actor is None and scope != Scope("platform"):
            raise AuthorizationDenied("Unresolved authentication cannot claim tenant scope")
        identifier(correlation_id)
        if type(resources) is not frozenset:
            raise InvalidValue("Immutable verified resource bindings required")
        for resource in resources:
            identifier(resource)
        self._tx, self.scope, self.actor = transaction, scope, actor
        self.correlation_id, self.resources, self.clock = correlation_id, resources, clock
        self.staged = ()
        self.staged_events = ()

    @property
    def organization_id(self):
        return self.scope.organization_id

    @classmethod
    def from_unit(cls, unit, scope, actor, correlation_id, resources, clock):
        return cls(unit._resources(), scope, actor, correlation_id, resources, clock)

    def append(self, event: AuditEvent) -> AuditRecord:
        return self._tx.perform(lambda: self._append(event))

    def _append(self, event):
        if type(event) is not AuditEvent:
            raise InvalidValue("Canonical AuditEvent required")
        event.__post_init__()
        if (
            event.scope != self.scope or event.principal != self.actor
            or event.correlation_id != self.correlation_id
            or event.classification != "internal" or event.redacted_metadata != RedactedMetadata()
            or event.execution_id is not None or event.policy_decision_id is not None
            or (event.resource is not None and event.resource.resource_id not in self.resources)
            or event.occurred_at > self.clock.now()
        ):
            raise AuthorizationDenied("Canonical Audit binding mismatch")
        if event.audit_event_id in self.staged:
            # Canonical storage itself is idempotent; the operation coordinator
            # must not accidentally invoke the same mandatory stage twice.
            raise InvalidValue("Mandatory Audit event already staged")
        expected = (
            EventType.ORGANIZATION_CHANGE if event.action in ORG_ACTIONS else
            EventType.WORKSPACE_CHANGE if event.action in WS_ACTIONS else None
        )
        if event.resource is not None:
            expected_kind = (
                "principal" if event.action in {
                    "organization.initial-administration", "workspace.initial-administration",
                }
                else "organization" if event.action in ORG_ACTIONS else "workspace"
            )
            if event.resource.kind != expected_kind:
                raise AuthorizationDenied("Canonical Audit resource kind mismatch")
        elif event.outcome is Outcome.SUCCEEDED and event.action in {
            "organization.create", "workspace.create",
            "organization.initial-administration", "workspace.initial-administration",
        }:
            raise AuthorizationDenied("Required creation Audit resource unavailable")
        if event.outcome is Outcome.DENIED:
            if event.resource is not None:
                raise AuthorizationDenied("Security denial cannot expose target metadata")
            expected = EventType.AUTHORIZATION_DENIED if self.actor else EventType.AUTHENTICATION
        if self.actor is None and (
            event.action != "identity.http.denial" or event.outcome not in {
                Outcome.DENIED, Outcome.FAILED,
            }
        ):
            raise AuthorizationDenied("Unresolved actor restricted to authentication failure")
        if self.actor is None:
            expected = EventType.AUTHENTICATION
        if event.event_type is not expected or (
            event.action not in ORG_ACTIONS | WS_ACTIONS | {"identity.http.denial"}
        ):
            raise AuthorizationDenied("Unsupported management Audit action")
        connection = self._tx._connection
        if self.scope.kind == "organization":
            record = PostgresAuditStore.append_intent_on(self, connection, event)
        else:
            lock = self._tx._execute(
                text(
                    "SELECT head_sequence,head_digest "
                    "FROM audit.fp005_platform_chain_lock()"
                ),
                {},
            ).mappings().one()
            checkpoint = verify_platform_history_with_executor(self._tx._execute)
            if (
                checkpoint.last_sequence != (lock["head_sequence"] or 0)
                or checkpoint.last_digest != lock["head_digest"]
            ):
                raise DependencyUnavailable("Platform Audit chain unavailable")
            previous = checkpoint.last_digest
            accepted = self._tx._execute(
                text(
                    "SELECT * FROM audit.fp005_append_management("
                    ":id,:event_type,:occurred,:principal,:principal_type,:action,:outcome,"
                    ":reason,:request,:correlation,:resolution,:resource,:kind,:revision,"
                    ":previous,:digest)"
                ),
                self._parameters(event, previous, compute_digest(event)),
            ).one()
            record = chain_record(
                event, accepted.accepted_sequence, accepted.accepted_previous_digest,
            )
        self._tx.perform(lambda: None)
        self.staged += (event.audit_event_id,)
        self.staged_events += (event,)
        return record

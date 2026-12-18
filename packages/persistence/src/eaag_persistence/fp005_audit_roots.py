"""Private S05 orchestration-owned lifecycle adapters, no runtime composition.

Business work reuses S02's root and participant unchanged. Audit-only owns a
fresh root with no business repository interface. Normal capability verification
still fails closed until S06 activation. No engine, credential or fallback here.
"""

from dataclasses import dataclass

from eaag_application.audit.operation_ports import AuditRootStartFailure, Completion
from eaag_domain.audit import AuditEvent, Outcome
from eaag_domain.errors import DependencyUnavailable, InvalidValue, InvariantViolation
from eaag_domain.governance import Scope
from eaag_domain.values import PrincipalReference, identifier
from sqlalchemy import text

from eaag_persistence.fp005_audit import FP005AuditParticipant
from eaag_persistence.fp005_resources import BorrowedResourceTransaction
from eaag_persistence.fp005_target import PORT, FP005TargetVerifier
from eaag_persistence.fp005_unit_of_work import FP005ResourceUnitOfWork


@dataclass(frozen=True, slots=True)
class CanonicalAuditBinding:
    """Trusted server attribution snapshot; never a client authority DTO."""

    scope: Scope
    actor: PrincipalReference | None
    correlation_id: str
    resources: frozenset[str]

    def __post_init__(self):
        if not isinstance(self.scope, Scope) or self.scope.kind not in {"platform", "organization"}:
            raise InvalidValue("Explicit canonical partition required")
        if self.actor is not None and not isinstance(self.actor, PrincipalReference):
            raise InvalidValue("Verified actor required")
        identifier(self.correlation_id)
        if type(self.resources) is not frozenset:
            raise InvalidValue("Immutable resource references required")
        for resource in self.resources:
            identifier(resource)

    def participant(self, borrowed, clock):
        return FP005AuditParticipant(
            borrowed, self.scope, self.actor, self.correlation_id, self.resources, clock,
        )


class FP005BusinessAuditRoot:
    """Orchestration wrapper on S02; not exposed as a borrowed participant."""

    def __init__(self, unit, participant, required_success_ids):
        participants = (
            (participant,) if isinstance(participant, FP005AuditParticipant) else participant
        )
        if (
            not isinstance(unit, FP005ResourceUnitOfWork)
            or type(participants) is not tuple or not participants
            or any(
                not isinstance(p, FP005AuditParticipant) or p._tx is not unit._resources()
                or (
                    p.scope.organization_id is not None
                    and p.scope.organization_id != unit._scope.organization_id
                )
                for p in participants
            )
            or type(required_success_ids) is not frozenset or not required_success_ids
        ):
            raise InvalidValue("Bound same-root mandatory Audit required")
        if (
            len({p.scope for p in participants}) != len(participants)
            or len({p.actor for p in participants}) != 1
            or len({p.correlation_id for p in participants}) != 1
        ):
            raise InvalidValue("Conflicting canonical Audit bindings")
        self.unit, self.audits = unit, participants
        self._original_driver = unit._driver
        self.required_success_ids = required_success_ids
        self._completion = None

    def append(self, event: AuditEvent):
        if type(event) is not AuditEvent or event.outcome is not Outcome.SUCCEEDED:
            self.mark_failed()
            raise InvalidValue("Business success Audit required")
        participant = next((p for p in self.audits if p.scope == event.scope), None)
        if participant is None:
            self.mark_failed()
            raise InvalidValue("Unbound canonical Audit scope")
        return participant.append(event)

    def ensure(self, event):
        self.unit._require_active()
        existing = [
            item for p in self.audits for item in p.staged_events
            if item.audit_event_id == event.audit_event_id
        ]
        if existing:
            if existing != [event]:
                self.mark_failed()
                raise InvalidValue("Conflicting mandatory Audit participation")
            return
        self.append(event)

    def mark_failed(self):
        self.unit._mark_failed()

    def terminated(self):
        return (
            self._completion is not None
            and not self.unit._connection.in_transaction()
            and not self.unit._connection.in_nested_transaction()
        )

    def rollback(self):
        if self._completion is Completion.ROLLED_BACK:
            return self._completion
        if self._completion is not None:
            return Completion.INDETERMINATE
        try:
            self.unit.rollback()
            if self.unit._connection.in_transaction():
                raise InvariantViolation("Business root still active")
            self._completion = Completion.ROLLED_BACK
        except Exception:
            self._completion = Completion.INDETERMINATE
            self.unit._connection.invalidate()
        return self._completion

    def commit(self):
        if self._completion is not None:
            return Completion.INDETERMINATE
        try:
            self.unit._require_active()
            staged = [event for p in self.audits for event in p.staged]
            facts = [event for p in self.audits for event in p.staged_events]
            if (
                len(staged) != len(set(staged))
                or frozenset(staged) != self.required_success_ids
                or [event.audit_event_id for event in facts] != staged
                or any(event.outcome is not Outcome.SUCCEEDED for event in facts)
            ):
                raise DependencyUnavailable("Required canonical Audit incomplete")
        except Exception:
            self.mark_failed()
            return self.rollback()
        try:
            # Only this orchestration-owned adapter may finish the SAME root.
            # S02's public commit remains disabled and is never monkeypatched.
            self.unit._root.commit()
        except Exception as error:
            state = getattr(getattr(error, "orig", None), "sqlstate", None)
            if state in {"40001", "40P01", "23514", "23505", "42501"}:
                self.mark_failed()
                return self.rollback()
            # Connection loss/ambiguous commit: never relabel by attempting
            # another rollback or canonical terminal event.
            self._completion = Completion.INDETERMINATE
            self.unit._finished = True
            self.unit._connection.invalidate()
            return self._completion
        self.unit._finished = True
        if self.unit._connection.in_transaction():
            self._completion = Completion.INDETERMINATE
            self.unit._connection.invalidate()
        else:
            self._completion = Completion.COMMITTED
        return self._completion


class FP005AuditOnlyRoot:
    """Fresh, verified Audit-only root. No business-state methods or replay."""

    def __init__(self, connection, binding: CanonicalAuditBinding, clock):
        self._connection = connection
        self._root = None
        self._completion = None
        self._failed = False
        self._driver = None
        self._participant = None
        try:
            verifier = FP005TargetVerifier(PORT)
            verifier.require_endpoint(connection.engine.url)
            if (
                connection.closed or connection.invalidated or connection.in_transaction()
                or connection.in_nested_transaction()
            ):
                raise InvariantViolation("Clean dedicated Audit-only connection required")
            self._driver = connection.connection.driver_connection
            if self._driver.autocommit is not False:
                raise InvariantViolation("Audit autocommit prohibited")
            self._root = connection.begin()
            self._active()
            verifier.verify_on(connection, require_management_capabilities=True)
            if connection.exec_driver_sql("SHOW transaction_isolation").scalar_one() != (
                "read committed"
            ):
                raise InvariantViolation("Audit-only isolation mismatch")
            # After the Business Root is terminated, no Organization/Governance
            # locks are reacquired. Canonical writer only acquires Audit locks.
            if binding.scope.organization_id is not None:
                connection.execute(
                    text("SELECT set_config('eaag.organization_id',:org,true)"),
                    {"org": binding.scope.organization_id.value},
                )
            borrowed = BorrowedResourceTransaction(connection, self._active, self._poison)
            self._participant = binding.participant(borrowed, clock)
        except BaseException as error:
            if self._root is not None:
                cleanup = self.rollback()
                if isinstance(error, Exception):
                    raise AuditRootStartFailure(cleanup) from None
            raise

    def _poison(self):
        self._failed = True

    def _active(self):
        c = self._connection
        if (
            self._failed or self._completion is not None or self._root is None
            or not self._root.is_active or c.closed or c.invalidated
            or not c.in_transaction() or c.in_nested_transaction()
            or c.get_transaction() is not self._root
            or c.connection.driver_connection is not self._driver
            or self._driver.autocommit is not False
        ):
            self._poison()
            raise InvariantViolation("Audit-only root unavailable")

    def terminated(self):
        return self._completion is not None and not self._connection.in_transaction()

    def append(self, event):
        self._active()
        if self._participant.staged:
            self._poison()
            raise InvalidValue("Only one terminal denial/failure event permitted")
        if type(event) is not AuditEvent or event.outcome not in {Outcome.DENIED, Outcome.FAILED}:
            self._poison()
            raise InvalidValue("Audit-only root cannot stage success")
        return self._participant.append(event)

    def rollback(self):
        if self._completion is Completion.ROLLED_BACK:
            return self._completion
        if self._completion is not None:
            return Completion.INDETERMINATE
        self._poison()
        try:
            if self._root is not None:
                if self._connection.get_transaction() is not self._root:
                    raise InvariantViolation("Audit-only root ownership changed")
                self._root.rollback()
            if self._connection.in_transaction():
                raise InvariantViolation("Audit-only root remains active")
            self._completion = Completion.ROLLED_BACK
        except Exception:
            self._completion = Completion.INDETERMINATE
            self._connection.invalidate()
        return self._completion


    def commit(self):
        try:
            self._active()
            if not self._participant.staged:
                raise DependencyUnavailable("Mandatory terminal Audit missing")
        except Exception:
            return self.rollback()
        try:
            self._root.commit()
        except Exception as error:
            state = getattr(getattr(error, "orig", None), "sqlstate", None)
            if state in {"40001", "40P01", "23514", "23505", "42501"}:
                return self.rollback()
            self._completion = Completion.INDETERMINATE
            self._connection.invalidate()
            return self._completion
        self._completion = Completion.COMMITTED
        if self._connection.in_transaction():
            self._completion = Completion.INDETERMINATE
            self._connection.invalidate()
        return self._completion


class FP005SequentialAuditRoots:
    """Single-operation owner boundary; factories are wired only by future S06.

    The outer composition owns connection-handle release (as in S02), including
    on startup rejection. No engine/factory defaults or implicit new connection.
    """

    def __init__(self, business_factory, audit_connection_factory, binding, clock):
        if (
            not callable(business_factory) or not callable(audit_connection_factory)
            or type(binding) is not CanonicalAuditBinding
        ):
            raise InvalidValue("Explicit owning factories and immutable attribution required")
        self._business_factory = business_factory
        self._audit_connection_factory = audit_connection_factory
        self._binding, self._clock = binding, clock
        self._business = None
        self._business_started = False
        self._audit_started = False

    def begin_business(self):
        if self._business_started:
            raise InvariantViolation("Business operation cannot be replayed")
        self._business_started = True
        business = self._business_factory()
        if not isinstance(business, FP005BusinessAuditRoot):
            raise InvalidValue("S02-bound business root required")
        self._business = business
        return business

    def begin_audit_only(self):
        if (
            self._business is None or self._audit_started
            or self._business._completion is not Completion.ROLLED_BACK
            or self._business.terminated() is not True
        ):
            raise InvariantViolation("Confirmed terminated business rollback required")
        self._audit_started = True
        connection = self._audit_connection_factory()
        if connection is self._business.unit._connection:
            raise InvariantViolation("Prior connection cannot cross into Audit-only root")
        if connection.connection.driver_connection is self._business._original_driver:
            raise InvariantViolation("Prior physical connection cannot cross Audit roots")
        return FP005AuditOnlyRoot(connection, self._binding, self._clock)


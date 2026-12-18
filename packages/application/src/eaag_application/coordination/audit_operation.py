"""Owner-controlled sequential roots; no participant is a transaction owner.

Callbacks are trusted application DB staging use cases only, never protected
external effects. S06 composition supplies the roots; no runtime factory here.
"""

from collections.abc import Callable

from eaag_domain.audit import AuditEvent, Outcome
from eaag_domain.errors import (
    AuthorizationDenied,
    DependencyUnavailable,
    DomainError,
    InvalidValue,
)

from eaag_application.audit.operation_ports import (
    AuditOperationRoots,
    AuditPersistence,
    AuditRootStartFailure,
    Completion,
    DiagnosticReport,
    OperationalDiagnostic,
    OperationalDiagnosticCode,
    OperationalDiagnostics,
    OperationResult,
    ReportingStatus,
)


class AuditedOperation:
    def __init__(self, roots: AuditOperationRoots, diagnostics: OperationalDiagnostics):
        if (
            roots is None or diagnostics is None
            or not callable(getattr(diagnostics, "report", None))
        ):
            raise InvalidValue("Mandatory operation dependencies required")
        self.roots, self.diagnostics = roots, diagnostics

    def _report(self, code, correlation, reports):
        diagnostic = OperationalDiagnostic(code, correlation)
        try:
            self.diagnostics.report(diagnostic)
            status = ReportingStatus.RETURNED_DELIVERY_UNCONFIRMED
        except Exception:
            # No secondary exception, fallback, retry or recursive reporting.
            status = ReportingStatus.FAILED_DELIVERY_UNCONFIRMED
        reports.append(DiagnosticReport(diagnostic, status))

    @staticmethod
    def _error(error):
        return error if isinstance(error, DomainError) else DependencyUnavailable(
            "Protected operation unavailable",
        )

    @staticmethod
    def _complete(root, method):
        try:
            value = getattr(root, method)()
            possible = {Completion.ROLLED_BACK}
            if method == "commit":
                possible.add(Completion.COMMITTED)
            if value in possible and root.terminated() is True:
                return value
        except Exception:
            pass
        return Completion.INDETERMINATE

    def execute(
        self, stage: Callable, success: tuple[AuditEvent, ...],
        denied: AuditEvent, failed: AuditEvent,
    ) -> OperationResult:
        """Only frozen, server-attributed canonical events cross the two roots.

        Events are prepared by the owning use case using authoritative facts;
        every infrastructure participant independently enforces actor/scope.
        No public endpoint accepts an AuditEvent or the staging callback.
        """
        if (
            not callable(stage) or type(success) is not tuple or not 1 <= len(success) <= 16
            or any(type(event) is not AuditEvent for event in (*success, denied, failed))
        ):
            raise InvalidValue("Bounded canonical operation events required")
        events = (*success, denied, failed)
        for event in events:
            event.__post_init__()
        correlation = success[0].correlation_id
        if (
            any(event.outcome is not Outcome.SUCCEEDED for event in success)
            or denied.outcome is not Outcome.DENIED or failed.outcome is not Outcome.FAILED
            or any(event.correlation_id != correlation for event in events)
            or len({event.audit_event_id for event in events}) != len(events)
        ):
            raise InvalidValue("Invalid operation Audit outcomes or correlation")
        reports = []
        success_audit_failed = False
        root = self.roots.begin_business()
        try:
            # The use case closes over borrowed services only. Never hand a
            # participant the orchestration owner's commit/rollback interface.
            value = stage()
        except Exception as error:
            primary = self._error(error)
        else:
            try:
                for event in success:
                    # SEC-01 may already have staged the canonical event on
                    # this exact root. Owner verifies matching persisted
                    # participation rather than invoking a duplicate append.
                    root.ensure(event)
            except Exception:
                primary = DependencyUnavailable("Required canonical Audit unavailable")
                success_audit_failed = True
            else:
                completion = self._complete(root, "commit")
                if completion is Completion.COMMITTED:
                    return OperationResult(completion, AuditPersistence.COMMITTED, None, (), value)
                if completion is Completion.ROLLED_BACK:
                    primary = DependencyUnavailable("Protected transaction failed")
                else:
                    self._report(
                        OperationalDiagnosticCode.BUSINESS_COMMIT_INDETERMINATE,
                        correlation, reports,
                    )
                    # Unknown commit is never replayed or reclassified by
                    # trying a rollback afterwards; owner discards resources.
                    return OperationResult(
                        Completion.INDETERMINATE, AuditPersistence.INDETERMINATE,
                        DependencyUnavailable("Transaction outcome unavailable"), tuple(reports),
                    )
        try:
            root.mark_failed()
        except Exception:
            # Cleanup still must be attempted.
            pass
        completion = self._complete(root, "rollback")
        if success_audit_failed:
            self._report(OperationalDiagnosticCode.MANDATORY_AUDIT_FAILED, correlation, reports)
        if completion is not Completion.ROLLED_BACK:
            self._report(
                OperationalDiagnosticCode.BUSINESS_ROLLBACK_INDETERMINATE, correlation, reports,
            )
            return OperationResult(
                Completion.INDETERMINATE, AuditPersistence.NOT_ATTEMPTED,
                DependencyUnavailable("Transaction outcome unavailable"), tuple(reports),
            )
        terminal = denied if isinstance(primary, AuthorizationDenied) else failed
        persistence = AuditPersistence.NOT_ATTEMPTED
        try:
            # No connection, participant, callback or business result is passed.
            audit = self.roots.begin_audit_only()
        except Exception as error:
            self._report(OperationalDiagnosticCode.MANDATORY_AUDIT_FAILED, correlation, reports)
            persistence = AuditPersistence.FAILED
            if (
                isinstance(error, AuditRootStartFailure)
                and error.cleanup is Completion.INDETERMINATE
            ):
                self._report(
                    OperationalDiagnosticCode.AUDIT_ROLLBACK_INDETERMINATE,
                    correlation, reports,
                )
        else:
            try:
                audit.append(terminal)
            except Exception:
                persistence = AuditPersistence.FAILED
                cleanup = self._complete(audit, "rollback")
                self._report(OperationalDiagnosticCode.MANDATORY_AUDIT_FAILED, correlation, reports)
                if cleanup is Completion.INDETERMINATE:
                    self._report(
                        OperationalDiagnosticCode.AUDIT_ROLLBACK_INDETERMINATE,
                        correlation, reports,
                    )
            else:
                audit_completion = self._complete(audit, "commit")
                if audit_completion is Completion.COMMITTED:
                    persistence = AuditPersistence.COMMITTED
                elif audit_completion is Completion.ROLLED_BACK:
                    persistence = AuditPersistence.FAILED
                    self._report(
                        OperationalDiagnosticCode.MANDATORY_AUDIT_FAILED, correlation, reports,
                    )
                else:
                    persistence = AuditPersistence.INDETERMINATE
                    self._report(
                        OperationalDiagnosticCode.AUDIT_COMMIT_INDETERMINATE, correlation, reports,
                    )
        return OperationResult(completion, persistence, primary, tuple(reports))

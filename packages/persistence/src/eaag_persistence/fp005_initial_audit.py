"""S03 InitialCanonicalAudit implementation over the S05 same-root participant."""

from eaag_domain.audit import AuditEvent
from eaag_domain.errors import InvalidValue
from eaag_domain.governance import Scope

from eaag_persistence.fp005_audit_roots import FP005BusinessAuditRoot


class FP005InitialCanonicalAudit:
    def __init__(self, owner: FP005BusinessAuditRoot, events: tuple[AuditEvent, ...]):
        if not isinstance(owner, FP005BusinessAuditRoot) or type(events) is not tuple:
            raise InvalidValue("Owning canonical initial Audit required")
        self._owner, self._events = owner, events

    def stage_initial_audit(self, actor, administration) -> bool:
        try:
            org_scope = administration.organization_scope
            ws_scope = administration.workspace_scope
            expected = {
                "organization.create": (Scope("platform"), org_scope.organization_id.value),
                "workspace.create": (org_scope, ws_scope.workspace_id.value),
                "organization.initial-administration": (
                    org_scope, administration.principal.principal_id,
                ),
            }
            if (
                len(self._events) != 3
                or any(type(event) is not AuditEvent for event in self._events)
                or tuple(event.action for event in self._events) != tuple(expected)
            ):
                raise InvalidValue("Three distinct initial Audit facts required")
            for event in self._events:
                scope, resource_id = expected[event.action]
                if (
                    event.principal != actor or event.scope != scope
                    or event.resource is None or event.resource.resource_id != resource_id
                ):
                    raise InvalidValue("Initial Audit attribution mismatch")
                self._owner.append(event)
            return True
        except BaseException:
            self._owner.mark_failed()
            raise

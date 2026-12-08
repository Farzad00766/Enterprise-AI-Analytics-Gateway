"""Explicit isolated transaction composition; imports start no services or migrations."""

from eaag_application.coordination.ports import CoordinationAudit
from eaag_application.coordination.service import Coordinator
from eaag_application.governance.ports import Audit, Authority, Clock
from eaag_application.identity.ports import OperatorAuthorization
from eaag_domain.errors import AuthorizationDenied
from eaag_persistence.configuration import TestDatabase, verify_target
from eaag_persistence.coordination import CoordinatedStore


def compose_coordination_test(
    *,
    mode: str,
    database: TestDatabase,
    authority: Authority,
    audit: Audit,
    security_audit: CoordinationAudit,
    operator: OperatorAuthorization,
    clock: Clock,
) -> Coordinator:
    if (
        mode != "isolated-coordination-test"
        or database.parsed().username != "eaag_s041_coordination"
    ):
        raise AuthorizationDenied("Production coordination disabled")
    engine = database.engine()
    try:
        verify_target(engine, "eaag_s041_coordination")
        return Coordinator(
            CoordinatedStore(engine), authority, audit, security_audit, operator, clock
        )
    except BaseException:
        engine.dispose()
        raise

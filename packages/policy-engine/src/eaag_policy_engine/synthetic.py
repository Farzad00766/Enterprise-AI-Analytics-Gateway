"""Synthetic-only PEP/audit evidence. No customer data, callbacks or external effects."""

from eaag_domain.errors import AuthorizationDenied, InvalidValue
from eaag_domain.policy import Decision, Invocation, Obligation
from eaag_domain.values import PrincipalReference, ResourceReference


class SyntheticOperation:
    def __init__(
        self,
        resource: ResourceReference,
        action: str,
        rows: tuple[int, ...] = (1,),
        *,
        max_rows_capable: bool = True,
    ) -> None:
        if type(rows) is not tuple or len(rows) > 10000 or any(type(v) is not int for v in rows):
            raise InvalidValue("invalid-synthetic-rows")
        self.resource, self.action, self.rows = resource, action, rows
        self.max_rows_capable = max_rows_capable
        self.invocations = 0

    def supports(self, obligations: tuple[Obligation, ...]) -> bool:
        return (
            type(obligations) is tuple
            and len(obligations) <= 1
            and all(
                type(o) is Obligation
                and o.kind == "max-rows"
                and self.max_rows_capable is True
                and o.enforcement_points == ("result-manager",)
                for o in obligations
            )
        )

    def perform(
        self, invocation: Invocation, obligations: tuple[Obligation, ...]
    ) -> tuple[int, ...]:
        if (
            invocation.resource != self.resource
            or invocation.action != self.action
            or not self.supports(obligations)
            or any(o.scope != invocation.scope or len(self.rows) > o.value for o in obligations)
        ):
            raise AuthorizationDenied("Synthetic enforcement requirement unavailable")
        self.invocations += 1
        return self.rows


class SyntheticAudit:
    def __init__(self, *, available: bool = False) -> None:
        self.available = available
        self.events: list[tuple[str, str, str, str, str]] = []

    def record(
        self,
        decision: Decision,
        invocation: Invocation,
        principal: PrincipalReference | None,
        phase: str,
    ) -> bool:
        if self.available is not True:
            return False
        self.events.append(
            (
                decision.decision_id,
                invocation.request_id,
                invocation.correlation_id,
                decision.result.effect.value,
                phase,
            )
        )
        return True

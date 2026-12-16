"""FP004-SEC-01: additive controlled principal-self context, never a tenant/platform grant."""

from dataclasses import dataclass
from datetime import datetime

from eaag_domain.errors import InvalidValue
from eaag_domain.identity import AuthenticatedIdentity
from eaag_domain.policy import Effect, Evaluation
from eaag_domain.values import PrincipalType, aware_timestamp, identifier


@dataclass(frozen=True)
class PrincipalSelfContext:
    identity: AuthenticatedIdentity
    target_principal_id: str
    action: str
    mode: str

    def evaluate(self, now: datetime) -> Evaluation:
        aware_timestamp(now)
        if not isinstance(self.identity, AuthenticatedIdentity):
            raise InvalidValue("verified-identity-required")
        identifier(self.target_principal_id)
        auth = self.identity.authentication
        allowed = (
            self.mode == "controlled-development"
            and self.action == "identity.read-self"
            and self.identity.principal.principal_type is PrincipalType.HUMAN_USER
            and self.identity.principal.principal_id == auth.subject == self.target_principal_id
            and auth.issuer == "eaag-local-isolated"
            and auth.authenticated_at <= now < auth.expires_at
        )
        return Evaluation(
            Effect.ALLOW if allowed else Effect.DENY,
            "isolated-scoped-permit" if allowed else "authorization-input-unavailable",
        )

"""Fresh authoritative contexts are inputs, never final permission to perform an action."""

from datetime import timedelta

from eaag_domain.context import ResolvedTenantContext, ScopeSelector, security_time
from eaag_domain.errors import (
    AuthorizationDenied,
    ConcurrencyConflict,
    DependencyUnavailable,
    InvalidValue,
)
from eaag_domain.governance import PERMISSIONS
from eaag_domain.organizations import MembershipStatus
from eaag_domain.values import PrincipalType

from eaag_application.context.ports import (
    ContextClock,
    ContextReferences,
    ContextStore,
    DelegationVerifier,
)
from eaag_application.governance.ports import CandidatePermissions
from eaag_application.identity.session_ports import SessionFacts, SessionInput
from eaag_application.organizations.context_ports import MembershipFacts


class DenyDelegation:
    def require_unsupported(self, evidence: object) -> None:
        raise AuthorizationDenied("Delegation unsupported")


class ContextResolver:
    @staticmethod
    def require_management_projection(facts, now, action, *, recovery=False):
        """FP005 bounded management extension, not a tenant execution context.

        The owning transaction must acquire all facts on the same authoritative
        snapshot. Platform never follows from missing tenant selectors.
        Suspended resources can only enter explicit metadata/recovery operations.
        """
        from eaag_application.policy.ports import ManagementFacts

        if not isinstance(facts, ManagementFacts):
            raise AuthorizationDenied("Authoritative management facts required")
        security_time(now)
        identity, candidates, scope = facts.identity, facts.candidates, facts.scope
        auth = identity.authentication
        if (
            identity.principal.principal_type is not PrincipalType.HUMAN_USER
            or auth.subject != identity.principal.principal_id
            or auth.methods != ("password",) or auth.strength != "single-factor"
            or auth.issuer != "eaag-local-isolated"
            or not auth.authenticated_at <= now < auth.expires_at
            or candidates.principal != identity.principal or candidates.scope != scope
            or candidates.evaluated_at != now
            or candidates.status != "candidate-only-not-policy-allow"
        ):
            raise AuthorizationDenied("Invalid management context")
        if scope.kind == "platform":
            if not candidates.permissions:
                raise AuthorizationDenied("Explicit platform authority required")
            return facts
        if not facts.memberships_active or not candidates.memberships:
            raise AuthorizationDenied("Independent active memberships required")
        allow_recovery = recovery and action.endswith((".read", ".list", ".reactivate"))
        if not allow_recovery and (
            not facts.organization_active or not facts.workspace_active
        ):
            raise AuthorizationDenied("Inactive effective management context")
        return facts

    def __init__(
        self,
        store: ContextStore,
        clock: ContextClock,
        references: ContextReferences,
        delegation: DelegationVerifier,
        *,
        lifetime_seconds: int = 30,
    ) -> None:
        if type(lifetime_seconds) is not int or not 1 <= lifetime_seconds <= 60:
            raise InvalidValue("Isolated context lifetime must be 1..60 seconds")
        self.store, self.clock, self.references, self.delegation = (
            store,
            clock,
            references,
            delegation,
        )
        self.lifetime = timedelta(seconds=lifetime_seconds)

    def resolve(
        self,
        authentication: SessionInput,
        selector: ScopeSelector,
        *,
        request_id: str,
        correlation_id: str,
        delegation: object | None = None,
    ) -> ResolvedTenantContext:
        try:
            return self._resolve(
                authentication,
                selector,
                request_id=request_id,
                correlation_id=correlation_id,
                delegation=delegation,
            )
        except (AuthorizationDenied, ConcurrencyConflict, DependencyUnavailable, InvalidValue):
            raise
        except Exception:
            raise DependencyUnavailable("Context facts unavailable") from None

    def _resolve(
        self,
        authentication: SessionInput,
        selector: ScopeSelector,
        *,
        request_id: str,
        correlation_id: str,
        delegation: object | None = None,
    ) -> ResolvedTenantContext:
        if delegation is not None:
            self.delegation.require_unsupported(delegation)
            # No positive delegation implementation is supported even if a bad adapter returns.
            raise AuthorizationDenied("Delegation unsupported")
        if not isinstance(selector, ScopeSelector) or selector.scope.kind not in {
            "organization",
            "workspace",
        }:
            raise AuthorizationDenied("Supported explicit tenant scope required")
        now = self.clock.now()
        security_time(now)
        with self.store.begin() as facts:
            session = facts.authentication(authentication)
            if not isinstance(session, SessionFacts):
                raise DependencyUnavailable("Authentication facts unavailable")
            identity = session.identity
            auth = identity.authentication
            principal = identity.principal
            if (
                principal.principal_type is not PrincipalType.HUMAN_USER
                or auth.subject != principal.principal_id
            ):
                raise AuthorizationDenied("Authentication failed")
            if (
                auth.methods != ("password",)
                or auth.strength != "single-factor"
                or auth.issuer != "eaag-local-isolated"
            ):
                raise AuthorizationDenied("Unsupported authentication mechanism")
            for value in (auth.authenticated_at, auth.expires_at, session.valid_until):
                security_time(value)
            if not auth.authenticated_at <= now < session.valid_until <= auth.expires_at:
                raise AuthorizationDenied("Authentication failed")
            membership = facts.membership(authentication, selector.scope)
            if not isinstance(membership, MembershipFacts):
                raise DependencyUnavailable("Membership facts unavailable")
            org, ws, eligible = (
                membership.organization,
                membership.workspace,
                membership.eligibility,
            )
            scope = selector.scope
            if (
                not eligible.active
                or eligible.organization_id != scope.organization_id
                or eligible.workspace_id != scope.workspace_id
                or org.organization_id != scope.organization_id
                or org.principal_id != principal.principal_id
                or org.status is not MembershipStatus.ACTIVE
            ):
                raise AuthorizationDenied("Scoped context unavailable")
            if scope.kind == "workspace" and (
                ws is None
                or ws.organization_id != scope.organization_id
                or ws.workspace_id != scope.workspace_id
                or ws.principal_id != principal.principal_id
                or ws.status is not MembershipStatus.ACTIVE
                or eligible.workspace_version is None
            ):
                raise AuthorizationDenied("Scoped context unavailable")
            if scope.kind == "organization" and (
                ws is not None or eligible.workspace_version is not None
            ):
                raise AuthorizationDenied("Inconsistent scoped facts")
            mv = (org.version.value,) + ((ws.version.value,) if ws else ())
            candidates = facts.candidates(authentication, scope, mv, now)
            if not isinstance(candidates, CandidatePermissions):
                raise DependencyUnavailable("Candidate facts unavailable")
            if (
                candidates.principal != principal
                or candidates.scope != scope
                or candidates.memberships != mv
                or candidates.evaluated_at != now
                or candidates.status != "candidate-only-not-policy-allow"
            ):
                raise AuthorizationDenied("Inconsistent candidate facts")
            versions = [
                ("principal", principal.principal_id, session.principal_version.value),
                ("credential", principal.principal_id, session.credential_version.value),
                ("organization", org.organization_id.value, eligible.organization_version.value),
                ("organization-membership", principal.principal_id, org.version.value),
            ]
            if ws is not None and eligible.workspace_version is not None:
                versions += [
                    ("workspace", ws.workspace_id.value, eligible.workspace_version.value),
                    ("workspace-membership", principal.principal_id, ws.version.value),
                ]
            versions += [("assignment", ref, version) for ref, version in candidates.assignments]
            versions += [("role", ref, version) for ref, version in candidates.roles]
            completed = self.clock.now()
            security_time(completed)
            if completed < now or completed >= min(now + self.lifetime, session.valid_until):
                raise AuthorizationDenied("Context acquisition exceeded validity")
            return ResolvedTenantContext(
                identity,
                scope,
                candidates.permissions,
                tuple(sorted(versions)),
                facts.origin,
                now,
                min(now + self.lifetime, session.valid_until),
                session.valid_until,
                request_id,
                correlation_id,
                self.references.identifier(),
                tuple((p.permission_id, p.action, p.scope_type) for p in PERMISSIONS),
            )

    def revalidate(
        self, authentication: SessionInput, previous: ResolvedTenantContext, selector: ScopeSelector
    ) -> ResolvedTenantContext:
        if (
            not isinstance(previous, ResolvedTenantContext)
            or not isinstance(selector, ScopeSelector)
            or previous.scope != selector.scope
        ):
            raise AuthorizationDenied("Context/scope mismatch")
        previous.require_current_time(self.clock.now())
        fresh = self.resolve(
            authentication,
            selector,
            request_id=previous.request_id,
            correlation_id=previous.correlation_id,
        )
        if (
            fresh.identity != previous.identity
            or fresh.versions != previous.versions
            or fresh.permissions != previous.permissions
            or fresh.origin != previous.origin
            or fresh.catalogue != previous.catalogue
            or fresh.authentication_valid_until != previous.authentication_valid_until
        ):
            raise ConcurrencyConflict("Context stale; discard and resolve anew")
        return fresh

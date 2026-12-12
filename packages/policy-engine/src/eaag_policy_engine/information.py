"""PIP through the accepted resolver, never another context's repositories or tables."""

from eaag_application.context.service import ContextResolver
from eaag_application.identity.session_ports import SessionInput
from eaag_domain.context import ResolvedTenantContext, ScopeSelector
from eaag_domain.errors import AuthorizationDenied, InvalidValue
from eaag_domain.policy import Invocation, PolicyContext, ResourceFacts


class ResolverInformation:
    def __init__(self, resolver: ContextResolver) -> None:
        self.resolver = resolver

    def resolve(self, authentication: object, invocation: Invocation) -> ResolvedTenantContext:
        if type(authentication) is not SessionInput:
            raise AuthorizationDenied("Authentication failed")
        return self.resolver.resolve(
            authentication,
            ScopeSelector(invocation.scope),
            request_id=invocation.request_id,
            correlation_id=invocation.correlation_id,
        )

    def revalidate(
        self, authentication: object, previous: PolicyContext, invocation: Invocation
    ) -> ResolvedTenantContext:
        if type(authentication) is not SessionInput or not isinstance(
            previous, ResolvedTenantContext
        ):
            raise AuthorizationDenied("Authentication failed")
        return self.resolver.revalidate(authentication, previous, ScopeSelector(invocation.scope))


class SyntheticResources:
    def __init__(self, resources: tuple[ResourceFacts, ...]) -> None:
        if (
            type(resources) is not tuple
            or len(resources) > 32
            or len({r.reference for r in resources}) != len(resources)
        ):
            raise InvalidValue("invalid-synthetic-resources")
        for resource in resources:
            resource.__post_init__()
        self.resources = resources

    def resolve(self, invocation: Invocation) -> ResourceFacts:
        for resource in self.resources:
            if resource.reference == invocation.resource and resource.scope == invocation.scope:
                return resource
        raise AuthorizationDenied("Scoped resource unavailable")

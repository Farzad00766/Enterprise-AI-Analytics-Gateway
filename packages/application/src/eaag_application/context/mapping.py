"""Canonical internal-wire TenantContext only; never serialize private fact evidence."""

from eaag_domain.context import ResolvedTenantContext


def tenant_context_contract(value: ResolvedTenantContext) -> dict[str, object]:
    auth = value.identity.authentication
    result: dict[str, object] = {
        "principal": {
            "principalId": value.identity.principal.principal_id,
            "principalType": value.identity.principal.principal_type.value,
        },
        "organizationId": value.scope.organization_id.value if value.scope.organization_id else "",
        "authenticationContext": {
            "issuer": auth.issuer,
            "subject": auth.subject,
            "sessionId": auth.session_id,
            "authenticatedAt": auth.authenticated_at.isoformat(),
            "expiresAt": auth.expires_at.isoformat(),
            "methods": list(auth.methods),
            "strength": auth.strength,
        },
        "requestId": value.request_id,
        "correlationId": value.correlation_id,
        "authorizationContextReference": value.authorization_context_reference,
    }
    if value.scope.workspace_id:
        result["workspaceId"] = value.scope.workspace_id.value
    return result

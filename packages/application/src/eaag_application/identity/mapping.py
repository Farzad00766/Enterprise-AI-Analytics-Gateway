"""Canonical public mappings never expose credentials, token digests or bearer material."""

from eaag_domain.identity import AuthenticatedIdentity, Principal


def principal_to_contract(value: Principal) -> dict[str, object]:
    return {
        "principalId": value.reference.principal_id,
        "principalType": value.reference.principal_type.value,
        "displayName": value.display_name.value,
        "status": value.status.value,
        "version": value.version.value,
    }


def identity_to_contract(value: AuthenticatedIdentity) -> dict[str, object]:
    context = value.authentication
    return {
        "principal": {
            "principalId": value.principal.principal_id,
            "principalType": value.principal.principal_type.value,
        },
        "authentication": {
            "issuer": context.issuer,
            "subject": context.subject,
            "sessionId": context.session_id,
            "authenticatedAt": context.authenticated_at.isoformat(),
            "expiresAt": context.expires_at.isoformat(),
            "methods": list(context.methods),
            "strength": context.strength,
        },
    }

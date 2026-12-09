"""Identity-owned session verification; sensitive binding never escapes this adapter."""

from eaag_application.identity.session_ports import SessionFacts, SessionInput, SessionInputs
from eaag_domain.errors import AuthorizationDenied
from eaag_domain.identity import AuthenticatedIdentity, AuthenticationContext
from eaag_domain.values import ConcurrencyVersion, PrincipalReference, PrincipalType
from sqlalchemy import Connection, text


class ContextIdentity:
    def __init__(self, connection: Connection, inputs: SessionInputs) -> None:
        self.connection, self.inputs = connection, inputs

    def parameters(self, value: SessionInput) -> dict[str, object]:
        return {"digest": self.inputs.identity_adapter_digest(value)}

    def authentication(self, value: SessionInput) -> SessionFacts:
        row = (
            self.connection.execute(
                text("SELECT * FROM identity.context_session(:digest)"), self.parameters(value)
            )
            .mappings()
            .one_or_none()
        )
        if row is None:
            raise AuthorizationDenied("Authentication failed")
        principal = PrincipalReference(row["principal_id"], PrincipalType(row["principal_type"]))
        identity = AuthenticatedIdentity(
            principal,
            AuthenticationContext(
                row["issuer"],
                principal.principal_id,
                row["session_id"],
                row["issued_at"],
                row["expires_at"],
                ("password",),
                "single-factor",
            ),
        )
        return SessionFacts(
            identity,
            ConcurrencyVersion(row["principal_version"]),
            ConcurrencyVersion(row["credential_version"]),
            min(row["expires_at"], row["idle_expires_at"]),
        )

"""Platform-owned isolated identity records. No Organization/Governance table traversal."""

from datetime import datetime, timedelta
from types import TracebackType
from typing import Any, Self

from eaag_application.identity.ports import IdentityTransaction
from eaag_domain.errors import AuthorizationDenied, ConcurrencyConflict, DependencyUnavailable, InvariantViolation
from eaag_domain.identity import (
    AccountStatus,
    AuthenticationContext,
    Credential,
    ExternalIdentityReference,
    IdentityPreferences,
    Principal,
    SecretText,
    Session,
)
from eaag_domain.values import BusinessTimezone, ConcurrencyVersion, PrincipalReference, PrincipalType, ResourceName
from sqlalchemy import Connection, Engine, text

from eaag_persistence.configuration import verify_target
from eaag_persistence.repositories import database_call


class IdentityPostgresTransaction(IdentityTransaction):
    def __init__(self, engine: Engine) -> None:
        self.engine = engine
        self.connection: Connection | None = None
        self.finished = False
        self.used = False

    def __enter__(self) -> Self:
        if self.used:
            raise InvariantViolation("Identity transaction cannot be reused")
        self.used = True
        self.verify_target()
        try:
            self.connection = database_call(self.engine.connect)
            self.connection.begin()
            self.run("SELECT pg_advisory_xact_lock(310016)")
        except BaseException as error:
            self.__exit__(type(error), error, error.__traceback__)
            raise
        return self

    def verify_target(self) -> None:
        """Historical default is unchanged; dedicated compositions override explicitly."""
        verify_target(self.engine, "eaag_s03_identity")

    def run(self, sql: str, values: dict[str, Any] | None = None) -> Any:
        if self.connection is None or self.finished or not self.connection.in_transaction():
            raise InvariantViolation("Identity transaction is not active")
        try:
            return database_call(
                lambda: self.connection_required().execute(text(sql), values or {})
            )
        except BaseException:
            self.finished = True
            try:
                self.connection.rollback()
            except BaseException:
                # Preserve the original database/domain failure; __exit__ closes
                # the physical connection on every path.
                pass
            raise

    def connection_required(self) -> Connection:
        if self.connection is None:
            raise InvariantViolation("Identity connection unavailable")
        return self.connection

    def __exit__(
        self,
        kind: type[BaseException] | None,
        error: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        connection = self.connection
        if connection is None:
            return
        cleanup_error = None
        try:
            connection.rollback()
        except BaseException as failure:
            cleanup_error = failure
        try:
            connection.close()
        except BaseException as failure:
            if cleanup_error is None:
                cleanup_error = failure
        self.connection = None
        if kind is None and error is None and cleanup_error is not None:
            raise cleanup_error

    def commit_isolated(self) -> None:
        if self.finished:
            raise InvariantViolation("Identity transaction failed or finished")
        try:
            database_call(self.connection_required().commit)
        finally:
            self.finished = True

    def principal(self, principal_id: str) -> Principal | None:
        row = (
            self.run(
                "SELECT * FROM identity.principals WHERE principal_id=:id", {"id": principal_id}
            )
            .mappings()
            .one_or_none()
        )
        if row is None:
            return None
        return Principal(
            PrincipalReference(row["principal_id"], PrincipalType(row["principal_type"])),
            ResourceName(row["display_name"]),
            AccountStatus(row["status"]),
            ConcurrencyVersion(row["version"]),
            IdentityPreferences(row.get("locale", "en"), BusinessTimezone(row.get("business_timezone", "UTC"))),
        )

    def credential(self, principal_id: str) -> Credential | None:
        row = (
            self.run(
                "SELECT * FROM identity.credentials WHERE principal_id=:id", {"id": principal_id}
            )
            .mappings()
            .one_or_none()
        )
        return (
            Credential(
                row["principal_id"], SecretText(row["verifier"]), row["version"], row["revoked"]
            )
            if row
            else None
        )

    def principals(self) -> tuple[Principal, ...]:
        # Identity-owned projection. Callers must authorize directory scope first;
        # Organization visibility is supplied by its owning participant, not here.
        rows = self.run(
            "SELECT principal_id FROM identity.principals "
            "WHERE principal_type='human-user' ORDER BY principal_id COLLATE \"C\""
        ).scalars().all()
        return tuple(self.principal(key) for key in rows)

    def management_activity(self, scope, principal_id: str, authentication_digest: str) -> tuple[dict, ...]:
        if scope.kind not in {"platform", "organization"}:
            raise AuthorizationDenied("Unsupported identity activity scope")
        value = self.run(
            "SELECT audit.iam_p01_activity(:digest,:org,:target)",
            {"digest": authentication_digest,
             "org": scope.organization_id.value if scope.organization_id else None,
             "target": principal_id},
        ).scalar_one()
        if type(value) is not dict or set(value) != {"items"} or type(value["items"]) is not list or len(value["items"]) > 25:
            raise DependencyUnavailable("Invalid canonical identity activity projection")
        allowed = {"auditEventId", "occurredAt", "action", "outcome", "scope"}
        if any(type(row) is not dict or set(row) != allowed for row in value["items"]):
            raise DependencyUnavailable("Unexpected canonical identity activity disclosure")
        return tuple(value["items"])

    def save_principal(self, principal: Principal, expected: int) -> None:
        current = self.principal(principal.reference.principal_id)
        if (
            current is None or current.reference != principal.reference
            or current.version.value != expected or principal.version.value != expected + 1
        ):
            raise ConcurrencyConflict("Principal version conflict")
        if current.status != principal.status:
            protected = self.run(
                "SELECT principal_id FROM identity.installation WHERE singleton AND initialized"
            ).scalar_one_or_none()
            if protected == principal.reference.principal_id:
                raise AuthorizationDenied("Platform administrator replacement is unavailable")
        if current.status is AccountStatus.ACTIVE and principal.status is AccountStatus.DISABLED:
            # Existing owning coordinator checks managed-Organization continuity.
            self.run("SELECT identity.disable_coordinated(:id,:type,:version)", {
                "id": principal.reference.principal_id,
                "type": principal.reference.principal_type.value, "version": expected,
            })
            return
        preferences_changed = principal.preferences != current.preferences
        preference_sql = ",locale=:locale,business_timezone=:timezone" if preferences_changed else ""
        result = self.run(
            "UPDATE identity.principals SET display_name=:name,status=:status,version=:version " + preference_sql +
            " WHERE principal_id=:id AND version=:expected",
            {"id": principal.reference.principal_id, "name": principal.display_name.value,
             "status": principal.status.value, "version": principal.version.value, "expected": expected,
             "locale": principal.preferences.locale, "timezone": principal.preferences.timezone.value},
        )
        if result.rowcount != 1:
            raise ConcurrencyConflict("Principal version conflict")

    def sessions_for(self, principal_id: str) -> tuple[Session, ...]:
        digests = self.run(
            "SELECT digest FROM identity.sessions WHERE principal_id=:id ORDER BY session_id",
            {"id": principal_id},
        ).scalars().all()
        return tuple(self.session(digest) for digest in digests)

    def revoke_session_id(self, principal_id: str, session_id: str) -> None:
        result = self.run(
            "UPDATE identity.sessions SET revoked=true WHERE principal_id=:id AND session_id=:session",
            {"id": principal_id, "session": session_id},
        )
        if result.rowcount != 1:
            raise AuthorizationDenied("Session unavailable")

    def management_receipt(self, actor_id: str, operation_id: str) -> dict | None:
        return self.run(
            "SELECT receipt FROM identity.iam_operation_receipts WHERE actor_id=:actor AND operation_id=:operation",
            {"actor": actor_id, "operation": operation_id},
        ).scalar_one_or_none()

    def save_management_receipt(self, actor_id: str, operation_id: str, receipt: dict) -> None:
        import json

        self.run(
            "INSERT INTO identity.iam_operation_receipts(actor_id,operation_id,receipt) "
            "VALUES(:actor,:operation,CAST(:receipt AS jsonb))",
            {"actor": actor_id, "operation": operation_id, "receipt": json.dumps(receipt)},
        )

    def create_local(self, principal: Principal, verifier: SecretText) -> None:
        principal.require_active(human=True)
        custom_preferences = principal.preferences != IdentityPreferences()
        self.run(
            "INSERT INTO identity.principals(principal_id,principal_type,display_name,status,version"
            + (",locale,business_timezone" if custom_preferences else "")
            + ") VALUES (:id,:type,:name,:status,:version"
            + (",:locale,:timezone" if custom_preferences else "") + ")",
            {
                "id": principal.reference.principal_id,
                "type": principal.reference.principal_type.value,
                "name": principal.display_name.value,
                "status": principal.status.value,
                "version": principal.version.value,
                "locale": principal.preferences.locale,
                "timezone": principal.preferences.timezone.value,
            },
        )
        self.run(
            "INSERT INTO identity.credentials(principal_id,verifier,version) "
            "VALUES (:id,:verifier,1)",
            {"id": principal.reference.principal_id, "verifier": verifier.value},
        )

    def replace_password(self, principal_id: str, verifier: SecretText, expected: int) -> None:
        result = self.run(
            "UPDATE identity.credentials SET verifier=:verifier, version=version+1, revoked=false "
            "WHERE principal_id=:id AND version=:expected AND NOT revoked",
            {"id": principal_id, "verifier": verifier.value, "expected": expected},
        )
        if result.rowcount != 1:
            raise ConcurrencyConflict("Credential unavailable or version conflict")

    def disable(self, principal: Principal) -> None:
        result = self.run(
            "UPDATE identity.principals SET status=:status,version=:version "
            "WHERE principal_id=:id AND version=:expected",
            {
                "id": principal.reference.principal_id,
                "status": principal.status.value,
                "version": principal.version.value,
                "expected": principal.version.value - 1,
            },
        )
        if result.rowcount != 1:
            raise ConcurrencyConflict("Principal version conflict")

    def external(self, reference: ExternalIdentityReference) -> Principal | None:
        target = self.run(
            "SELECT principal_id FROM identity.external_bindings "
            "WHERE issuer=:issuer AND subject=:subject",
            {"issuer": reference.issuer, "subject": reference.subject},
        ).scalar_one_or_none()
        return self.principal(target) if target is not None else None

    def bind_external(self, reference: ExternalIdentityReference, principal_id: str) -> None:
        self.run(
            "INSERT INTO identity.external_bindings VALUES (:issuer,:subject,:id)",
            {"issuer": reference.issuer, "subject": reference.subject, "id": principal_id},
        )

    def add_session(self, session: Session) -> None:
        self.run(
            "INSERT INTO identity.sessions VALUES "
            "(:digest,:sid,:pid,:version,:issuer,'eaag-isolated',:issued,:expires,:idle,false)",
            {
                "digest": session.digest,
                "sid": session.context.session_id,
                "pid": session.principal_id,
                "version": session.credential_version,
                "issuer": session.context.issuer,
                "issued": session.context.authenticated_at,
                "expires": session.context.expires_at,
                "idle": session.idle_expires_at,
            },
        )

    def session(self, digest: str) -> Session | None:
        row = (
            self.run(
                "SELECT * FROM identity.sessions WHERE digest=:digest AND audience='eaag-isolated'",
                {"digest": digest},
            )
            .mappings()
            .one_or_none()
        )
        if row is None:
            return None
        context = AuthenticationContext(
            row["issuer"],
            row["principal_id"],
            row["session_id"],
            row["issued_at"],
            row["expires_at"],
            ("password",),
            "single-factor",
        )
        return Session(
            row["principal_id"],
            context,
            row["digest"],
            row["credential_version"],
            row["idle_expires_at"],
            row["revoked"],
        )

    def touch_session(self, digest: str, idle_expires_at: datetime) -> None:
        self.run(
            "UPDATE identity.sessions SET idle_expires_at=:idle "
            "WHERE digest=:digest AND NOT revoked",
            {"digest": digest, "idle": idle_expires_at},
        )

    def revoke(self, principal_id: str, digest: str | None = None) -> None:
        sql = "UPDATE identity.sessions SET revoked=true WHERE principal_id=:id"
        if digest is not None:
            sql += " AND digest=:digest"
        self.run(sql, {"id": principal_id, "digest": digest})

    def reserve(self, key: str, now: datetime, window: int, maximum: int) -> bool:
        row = (
            self.run("SELECT * FROM identity.throttles WHERE bucket=:key", {"key": key})
            .mappings()
            .one_or_none()
        )
        if row is None or now >= row["window_start"] + timedelta(seconds=window):
            self.run(
                "INSERT INTO identity.throttles VALUES (:key,:now,1) ON CONFLICT(bucket) "
                "DO UPDATE SET window_start=:now,attempts=1",
                {"key": key, "now": now},
            )
            return True
        if row["attempts"] >= maximum:
            return False
        self.run(
            "UPDATE identity.throttles SET attempts=attempts+1 WHERE bucket=:key", {"key": key}
        )
        return True

    def initialized(self) -> bool:
        return bool(
            self.run("SELECT initialized FROM identity.installation WHERE singleton").scalar_one()
        )

    def arm(self, kind: str, digest: str, target: str | None, expires_at: datetime) -> None:
        # Rearming revokes previous outstanding capabilities of the same kind/target.
        self.run(
            "UPDATE identity.capabilities SET revoked=true "
            "WHERE kind=:kind AND target IS NOT DISTINCT FROM :target",
            {"kind": kind, "target": target},
        )
        self.run(
            "INSERT INTO identity.capabilities(digest,kind,target,expires_at) "
            "VALUES (:digest,:kind,:target,:expires)",
            {"digest": digest, "kind": kind, "target": target, "expires": expires_at},
        )

    def consume(self, kind: str, digest: str, now: datetime) -> str | None:
        row = self.run(
            "UPDATE identity.capabilities SET consumed=true WHERE digest=:digest AND kind=:kind "
            "AND NOT consumed AND NOT revoked AND expires_at>:now RETURNING target",
            {"digest": digest, "kind": kind, "now": now},
        ).one_or_none()
        if row is None:
            raise AuthorizationDenied("Capability unavailable")
        return row[0] if isinstance(row[0], str) else None

    def cancel(self, kind: str, digest: str) -> None:
        self.run(
            "UPDATE identity.capabilities SET revoked=true WHERE digest=:digest AND kind=:kind",
            {"kind": kind, "digest": digest},
        )

    def complete_bootstrap(self, principal_id: str) -> None:
        if (
            self.run(
                "UPDATE identity.installation SET initialized=true,principal_id=:id "
                "WHERE singleton AND NOT initialized",
                {"id": principal_id},
            ).rowcount
            != 1
        ):
            raise AuthorizationDenied("Bootstrap unavailable")

    def synthetic_evidence(self, action: str, outcome: str, principal_id: str | None) -> None:
        self.run(
            "INSERT INTO s03_test.authentication_evidence(action,outcome,principal_id) "
            "VALUES (:a,:o,:p)",
            {"a": action, "o": outcome, "p": principal_id},
        )

    def synthetic_grant(self, principal_id: str) -> None:
        self.run(
            "INSERT INTO s03_test.initial_grant_evidence(principal_id) VALUES (:id)",
            {"id": principal_id},
        )


class IdentityPostgresStore:
    def __init__(self, engine: Engine) -> None:
        self.engine = engine

    def begin(self) -> IdentityPostgresTransaction:
        return IdentityPostgresTransaction(self.engine)

    def close(self) -> None:
        self.engine.dispose()

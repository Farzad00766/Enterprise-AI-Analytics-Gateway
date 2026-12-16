"""Dedicated FP-004 base-target verification; historical verifier stays unchanged.

No driver imports, engine construction, secret lookup or connection on import.
Verification operates on an explicitly supplied connection, never a generic DSN.
Platform Audit activation requires the additional reviewed capability migration.
"""

from dataclasses import dataclass

from eaag_domain.errors import AuthorizationDenied, DependencyUnavailable, InvalidValue

DATABASE = "eaag_fp004_controlled"
MARKER = "eaag-fp004-controlled-synthetic-only-v1"
BASE_REVISION = "s072_001"
ROLE = "eaag_s03_identity"
SERVER_VERSION = 170007


@dataclass(frozen=True)
class FP004TargetVerifier:
    port: int

    def __post_init__(self):
        if type(self.port) is not int or not 1024 <= self.port <= 65535:
            raise InvalidValue("Invalid dedicated FP-004 port")
        if self.port in {5173, 8765}:
            raise InvalidValue("Application port is not a database target")

    def require_endpoint(self, url):
        """Validate public endpoint fields only; never format the credential-bearing URL."""
        if (
            url.drivername != "postgresql+psycopg" or url.host != "127.0.0.1"
            or url.port != self.port or url.database != DATABASE
            or url.username != ROLE or url.query
        ):
            raise AuthorizationDenied("Unexpected FP-004 database endpoint")

    def verify_on(self, connection, *, require_platform_audit=False):
        """Inspect the dedicated base before any adapter mutation; no fallback."""
        try:
            identity = connection.exec_driver_sql(
                "SELECT current_database(), session_user, current_user, "
                "current_setting('server_version_num')::integer, "
                "shobj_description(oid,'pg_database') "
                "FROM pg_database WHERE datname=current_database()"
            ).one()
            if tuple(identity) != (DATABASE, ROLE, ROLE, SERVER_VERSION, MARKER):
                raise AuthorizationDenied("Unexpected FP-004 database identity")
            revision = connection.exec_driver_sql(
                "SELECT version_num FROM s02_migrations.alembic_version"
            ).scalars().all()
            expected_revision = "fp004_002" if require_platform_audit else BASE_REVISION
            if revision != [expected_revision]:
                raise AuthorizationDenied("Unexpected FP-004 base migration revision")
            safe = connection.exec_driver_sql(
                "SELECT NOT (rolsuper OR rolbypassrls OR rolcreaterole OR rolcreatedb "
                "OR rolinherit OR rolreplication), "
                "NOT EXISTS(SELECT 1 FROM pg_auth_members m WHERE m.member=r.oid), "
                "NOT EXISTS(SELECT 1 FROM pg_class c JOIN pg_namespace n "
                "ON n.oid=c.relnamespace WHERE c.relowner=r.oid "
                "AND n.nspname IN ('identity','organization','governance','audit')) "
                "FROM pg_roles r WHERE rolname=current_user"
            ).one()
            if tuple(safe) != (True, True, True):
                raise AuthorizationDenied("Unsafe FP-004 runtime role")
            capabilities = connection.exec_driver_sql(
                "SELECT has_function_privilege(current_user,"
                "'governance.initial_platform_role()','EXECUTE'), "
                "has_function_privilege(current_user,"
                "'governance.stage_initial_platform_grant(text)','EXECUTE')"
            ).one()
            if tuple(capabilities) != (True, True):
                raise AuthorizationDenied("Required FP-004 bootstrap capabilities unavailable")
            if require_platform_audit:
                allowed = connection.exec_driver_sql(
                    "SELECT has_function_privilege(current_user,"
                    "'audit.fp004_platform_history()','EXECUTE'), "
                    "has_function_privilege(current_user,"
                    "'audit.fp004_append_identity(text,text,timestamptz,text,text,text,"
                    "text,text,text,text,text,text,text)','EXECUTE')"
                ).one()
                if tuple(allowed) != (True, True):
                    raise AuthorizationDenied("Required platform Audit capability unavailable")
                secure = connection.exec_driver_sql(
                    "SELECT count(*)=2 AND bool_and(p.prosecdef "
                    "AND p.proconfig @> ARRAY['search_path=pg_catalog'] "
                    "AND r.rolname='eaag_s06_audit_writer' AND NOT r.rolcanlogin "
                    "AND NOT r.rolsuper AND NOT r.rolbypassrls "
                    "AND NOT EXISTS(SELECT 1 FROM aclexplode(coalesce("
                    "p.proacl,acldefault('f',p.proowner))) a "
                    "WHERE a.grantee=0 AND a.privilege_type='EXECUTE')) "
                    "FROM pg_proc p JOIN pg_roles r ON r.oid=p.proowner "
                    "WHERE p.pronamespace='audit'::regnamespace "
                    "AND p.proname IN ('fp004_platform_history','fp004_append_identity')"
                ).scalar_one()
                isolated = connection.exec_driver_sql(
                    "SELECT bool_and(c.relrowsecurity AND c.relowner<>r.oid "
                    "AND NOT has_table_privilege(current_user,c.oid,'SELECT') "
                    "AND NOT has_table_privilege(current_user,c.oid,'INSERT') "
                    "AND NOT has_table_privilege(current_user,c.oid,'UPDATE') "
                    "AND NOT has_table_privilege(current_user,c.oid,'DELETE')) "
                    "FROM pg_class c CROSS JOIN pg_roles r "
                    "WHERE c.oid IN ('audit.events'::regclass,'audit.outbox'::regclass) "
                    "AND r.rolname='eaag_s06_audit_writer'"
                ).scalar_one()
                if secure is not True or isolated is not True:
                    raise AuthorizationDenied("Unsafe platform Audit capability configuration")
        except AuthorizationDenied:
            raise
        except Exception:
            raise DependencyUnavailable("FP-004 target verification unavailable") from None

"""Dedicated FP005 target/capability verifier; no import-time connection or secrets.

Positive checks are intentionally separate from any FP004 or historical target.
Capability verification is fail-closed and is not evidence that SQL runtime was run.
"""

from dataclasses import dataclass

from eaag_domain.errors import AuthorizationDenied, DependencyUnavailable, InvalidValue

DATABASE = "eaag_fp005_controlled"
MARKER = "eaag-fp005-controlled-synthetic-only-v1"
ROLE = "eaag_s03_identity"
MANAGEMENT_ROLE = "eaag_fp005_management"
OPERATOR_ROLE = "eaag_fp005_operator"
APPROVAL_OWNER_ROLE = "eaag_fp005_approval_owner"
EXECUTION_OWNER_ROLE = "eaag_fp005_execution_owner"
PORT = 55485
BASE_REVISION = "s072_001"
REVISION = "fp005_008"
SERVER_VERSION = 170007


TARGET_PROFILES = {
    55485: (
        DATABASE, "eaag-fp005-controlled-synthetic-only-v1",
        "retained-fp005-v1",
    ),
    55486: (
        "eaag_fp005_final_controlled",
        "eaag-fp005-final-controlled-synthetic-only-v1",
        "final-fp005-v1",
    ),
    55488: (
        "eaag_fp005_capacity_controlled",
        "eaag-fp005-capacity-controlled-synthetic-only-v1",
        "capacity-fp005-v1",
    ),
}


@dataclass(frozen=True)
class FP005TargetVerifier:
    port: int
    expected_revision: str = REVISION

    def __post_init__(self):
        if type(self.port) is not int or self.port not in TARGET_PROFILES:
            raise InvalidValue("Reviewed FP005 numeric-loopback port required")
        if self.port in {5173, 8765}:
            raise InvalidValue("Application port is not a database target")
        if self.expected_revision not in {"fp005_007", "fp005_008"}:
            raise InvalidValue("Reviewed FP005 target revision required")

    @property
    def database(self):
        return TARGET_PROFILES[self.port][0]

    @property
    def marker(self):
        return TARGET_PROFILES[self.port][1]

    @property
    def profile(self):
        return TARGET_PROFILES[self.port][2]

    def require_endpoint(self, url):
        if (
            url.drivername != "postgresql+psycopg" or url.host != "127.0.0.1"
            or url.port != self.port or url.database != self.database
            or url.username != ROLE or url.query
        ):
            raise AuthorizationDenied("Unexpected FP005 database endpoint")

    def verify_on(self, connection, *, require_management_capabilities=False):
        try:
            identity = connection.exec_driver_sql(
                "SELECT current_database(), session_user, current_user, "
                "current_setting('server_version_num')::integer, "
                "shobj_description(oid,'pg_database') "
                "FROM pg_database WHERE datname=current_database()"
            ).one()
            if tuple(identity) != (
                self.database, ROLE, ROLE, SERVER_VERSION, self.marker,
            ):
                raise AuthorizationDenied("Unexpected FP005 database identity")
            revision = connection.exec_driver_sql(
                "SELECT version_num FROM s02_migrations.alembic_version"
            ).scalars().all()
            if revision != [self.expected_revision]:
                raise AuthorizationDenied("Unexpected FP005 migration revision")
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
                raise AuthorizationDenied("Unsafe FP005 runtime role")
            capabilities = connection.exec_driver_sql(
                "SELECT has_function_privilege(current_user,"
                "'governance.initial_platform_role()','EXECUTE'), "
                "has_function_privilege(current_user,"
                "'governance.stage_initial_platform_grant(text)','EXECUTE'), "
                "has_function_privilege(current_user,"
                "'audit.fp004_append_identity(text,text,timestamptz,text,text,text,"
                "text,text,text,text,text,text,text)','EXECUTE'), "
                "has_function_privilege(current_user,"
                "'audit.fp005_platform_history_bound()','EXECUTE'), "
                "has_function_privilege(current_user,"
                "'audit.fp005_platform_history_page(bigint,integer,bigint)','EXECUTE'), "
                "has_function_privilege(current_user,"
                "'audit.fp005_platform_chain_lock()','EXECUTE'), "
                "has_function_privilege(current_user,"
                "'audit.fp004_platform_history()','EXECUTE')"
            ).one()
            if tuple(capabilities) != (True, True, True, True, True, True, False):
                raise AuthorizationDenied("Required FP005 platform capabilities unavailable")
            if require_management_capabilities:
                allowed = connection.exec_driver_sql(
                    "SELECT has_function_privilege(current_user,"
                    "'organization.fp005_management_allowed()','EXECUTE')"
                ).scalar_one()
                if allowed is not True:
                    raise AuthorizationDenied("FP005 management capability unavailable")
                ready = connection.exec_driver_sql(
                    "SELECT organization.fp005_management_allowed()"
                ).scalar_one()
                if ready is not True:
                    raise AuthorizationDenied("FP005 management capability envelope incomplete")
            direct = connection.exec_driver_sql(
                "SELECT EXISTS(SELECT 1 FROM unnest(ARRAY["
                "'organization.organizations','organization.workspaces',"
                "'organization.organization_memberships','organization.workspace_memberships',"
                "'governance.roles','governance.assignments','governance.role_permissions',"
                "'audit.events','audit.outbox','audit.platform_chain_state']) t(name) "
                "CROSS JOIN unnest(ARRAY['SELECT','INSERT','UPDATE','DELETE']) p(privilege) "
                "WHERE has_table_privilege(current_user,to_regclass(name),privilege))"
            ).scalar_one()
            if direct is not False:
                raise AuthorizationDenied("FP005 runtime has direct tenant/Audit table privilege")
            secure = connection.exec_driver_sql(
                "SELECT count(*)=6 AND bool_and(p.prosecdef "
                "AND p.proconfig @> ARRAY['search_path=pg_catalog'] "
                "AND r.rolname='eaag_s06_audit_writer' AND NOT r.rolcanlogin "
                "AND NOT r.rolsuper AND NOT r.rolbypassrls "
                "AND NOT EXISTS(SELECT 1 FROM aclexplode(coalesce("
                "p.proacl,acldefault('f',p.proowner))) a "
                "WHERE a.grantee=0 AND a.privilege_type='EXECUTE')) "
                "FROM pg_proc p JOIN pg_roles r ON r.oid=p.proowner "
                "WHERE p.pronamespace='audit'::regnamespace "
                "AND p.proname IN ('fp004_platform_history','fp004_append_identity',"
                "'fp005_platform_history_bound','fp005_platform_history_page',"
                "'fp005_platform_chain_lock','fp005_platform_chain_advance')"
            ).scalar_one()
            isolated = connection.exec_driver_sql(
                "SELECT bool_and(c.relrowsecurity AND c.relowner<>r.oid "
                "AND NOT has_table_privilege(current_user,c.oid,'SELECT') "
                "AND NOT has_table_privilege(current_user,c.oid,'INSERT') "
                "AND NOT has_table_privilege(current_user,c.oid,'UPDATE') "
                "AND NOT has_table_privilege(current_user,c.oid,'DELETE')) "
                "FROM pg_class c CROSS JOIN pg_roles r "
                "WHERE c.oid IN ('audit.events'::regclass,'audit.outbox'::regclass,"
                "'audit.platform_chain_state'::regclass) "
                "AND r.rolname='eaag_s06_audit_writer'"
            ).scalar_one()
            chain_state = connection.exec_driver_sql(
                "SELECT c.relrowsecurity AND c.relforcerowsecurity "
                "AND NOT has_table_privilege(current_user,c.oid,'SELECT') "
                "AND NOT has_table_privilege(current_user,c.oid,'UPDATE') "
                "FROM pg_class c WHERE c.oid='audit.platform_chain_state'::regclass"
            ).scalar_one()
            if secure is not True or isolated is not True or chain_state is not True:
                raise AuthorizationDenied("Unsafe FP005 Audit capability configuration")
        except AuthorizationDenied:
            raise
        except Exception:
            raise DependencyUnavailable("FP005 target verification unavailable") from None

    def verify_management_profile(self, connection):
        """Bounded coordinated-management login profile; never grants authority.

        Sanitized per-step diagnostics identify the failed invariant and SQLSTATE
        without exposing DSN, parameters, arbitrary SQL or credential material.
        """
        def deny(step, message):
            error = AuthorizationDenied(f"{message} [step={step} sqlstate=none]")
            error.diagnostic = {"step": step, "sqlstate": None}
            return error

        def run(step, operation):
            try:
                return operation()
            except AuthorizationDenied as error:
                current = getattr(error, "diagnostic", None)
                if not isinstance(current, dict):
                    error.diagnostic = {"step": step, "sqlstate": None}
                raise
            except Exception as error:
                state = getattr(getattr(error, "orig", None), "sqlstate", None)
                safe = state if isinstance(state, str) and len(state) == 5 else None
                failure = DependencyUnavailable(
                    "FP005 management profile unavailable "
                    f"[step={step} sqlstate={safe or 'none'}]"
                )
                failure.diagnostic = {"step": step, "sqlstate": safe}
                raise failure from None

        try:
            identity = run("session_identity", lambda: connection.exec_driver_sql(
                "SELECT current_database(), session_user, current_user, "
                "current_setting('server_version_num')::integer, "
                "shobj_description(oid,'pg_database') "
                "FROM pg_database WHERE datname=current_database()"
            ).one())
            expected_identity = (
                self.database, MANAGEMENT_ROLE, MANAGEMENT_ROLE,
                SERVER_VERSION, self.marker,
            )
            if tuple(identity) != expected_identity:
                raise deny("session_identity", "Unexpected FP005 management identity")
            revision = run("migration_ledger", lambda: connection.exec_driver_sql(
                "SELECT version_num FROM s02_migrations.alembic_version"
            ).scalars().all())
            if revision != [self.expected_revision]:
                raise deny("migration_ledger", "Unexpected FP005 migration revision")
            safe = run("role_safety", lambda: connection.exec_driver_sql(
                "SELECT NOT (rolsuper OR rolbypassrls OR rolcreaterole OR rolcreatedb "
                "OR rolinherit OR rolreplication), "
                "NOT EXISTS(SELECT 1 FROM pg_auth_members m WHERE m.member=r.oid) "
                "FROM pg_roles r WHERE rolname=current_user"
            ).one())
            if tuple(safe) != (True, True):
                raise deny("role_safety", "Unsafe FP005 management role")
            direct = run("direct_table_privileges", lambda: connection.exec_driver_sql(
                "SELECT EXISTS(SELECT 1 FROM unnest(ARRAY["
                "'organization.organizations','organization.workspaces',"
                "'organization.organization_memberships','organization.workspace_memberships',"
                "'governance.roles','governance.assignments','governance.role_permissions',"
                "'governance.fp005_management_approvals',"
                "'governance.fp005_management_intents',"
                "'audit.events','audit.outbox','audit.platform_chain_state']) t(name) "
                "CROSS JOIN unnest(ARRAY['SELECT','INSERT','UPDATE','DELETE']) p(privilege) "
                "WHERE has_table_privilege(current_user,to_regclass(name),privilege))"
            ).scalar_one())
            if direct is not False:
                raise deny("direct_table_privileges",
                           "FP005 management has direct table privilege")
            grants = run("capability_grants", lambda: connection.exec_driver_sql(
                "SELECT "
                "NOT EXISTS(SELECT 1 FROM pg_proc p "
                " WHERE p.pronamespace IN ('governance'::regnamespace,'audit'::regnamespace) "
                " AND (p.proname IN ('fp005_issue_management_approval',"
                " 'fp005_issue_management_approval_bound','fp005_consume_management_approval',"
                " 'fp005_begin_management_execution','fp005_append_management')"
                " OR (p.pronamespace='audit'::regnamespace AND p.proname IN ("
                " 'fp005_platform_chain_lock','fp005_platform_chain_advance',"
                " 'fp005_platform_history_bound','fp005_platform_history_page'))) "
                " AND has_function_privilege(current_user,p.oid,'EXECUTE')), "
                "(SELECT count(*) FROM pg_proc p "
                " WHERE p.pronamespace='governance'::regnamespace "
                " AND p.proname IN ('fp005_execute_organization_create',"
                " 'fp005_execute_organization_update','fp005_execute_workspace_create',"
                " 'fp005_execute_workspace_update') "
                " AND has_function_privilege(current_user,p.oid,'EXECUTE'))=4"
            ).one())
            if tuple(grants) != (True, True):
                raise deny("capability_grants",
                           "Unsafe FP005 management capability grants")
        except (AuthorizationDenied, DependencyUnavailable):
            raise
        except Exception:
            failure = DependencyUnavailable(
                "FP005 management profile unavailable [step=unclassified sqlstate=none]"
            )
            failure.diagnostic = {"step": "unclassified", "sqlstate": None}
            raise failure from None

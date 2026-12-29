"""Strict VAL-AD-001 isolated target verifier; distinct from demo profile.

No engine construction or connection on import. This verifier binds every
startup readiness check to the attested task/cluster/database/marker/revision
and rejects retained, demo and arbitrary endpoints. It does not relax the
existing demo verifier or create an authorization bypass.
"""
import re
from eaag_persistence.acc01_target import verify_iam_permission_envelope

from eaag_domain.errors import AuthorizationDenied, InvalidValue
from eaag_persistence.fp005_target import FP005TargetVerifier, MANAGEMENT_ROLE, SERVER_VERSION


FORBIDDEN_PORTS = (55485, 55486, 55487, 55488, 55489, 8765)
EXPECTED_RUNTIME_ROLES = ("eaag_s03_identity", "eaag_fp005_management", "eaag_fp005_operator")


class IsolatedTargetVerifier:
    def __init__(self, attestation):
        if not isinstance(attestation, dict):
            raise InvalidValue("Isolated attestation object required")
        task = attestation.get("taskId")
        database = attestation.get("database")
        marker = attestation.get("marker")
        port = attestation.get("port")
        cluster = attestation.get("clusterId")
        if (
            attestation.get("profile") != "nexus-isolated-validation-v1"
            or attestation.get("schemaVersion") != "iam-p01-isolated-attestation-v1"
            or not isinstance(task, str) or re.fullmatch(r"nexus-val-[a-f0-9]{32}", task) is None
            or database != "nexus_val_" + task.removeprefix("nexus-val-")
            or marker != "nexus-validation:" + task
            or attestation.get("revision") != "acc01_008"
            or attestation.get("productionAllowed") is not False
            or attestation.get("ownerRole") != "nexus_validation_owner"
            or attestation.get("ownerSecret") != "bootstrap"
            or attestation.get("runtimeRoles") != list(EXPECTED_RUNTIME_ROLES)
            or type(port) is not int or not 1024 <= port <= 65535
            or port in FORBIDDEN_PORTS
            or not isinstance(cluster, (str, int)) or not str(cluster).isdigit()
            or len(str(cluster)) not in range(16, 25)
            or str(cluster) in {"7720967072081985574", "7720300443366457382"}
            or attestation.get("host", "127.0.0.1") != "127.0.0.1"
            or "revision" not in attestation
        ):
            raise InvalidValue("Strict VAL-AD-001 isolated attestation required")
        self.attestation = attestation
        self.port = port
        self.database = database
        self.marker = marker
        self.task_id = task
        self.cluster_id = str(cluster)
        self.expected_revision = "acc01_008"
        self.profile = "nexus-isolated-validation-v1"

    def _require_url(self, url, role):
        if (
            url.drivername != "postgresql+psycopg" or url.host != "127.0.0.1"
            or url.port != self.port or url.database != self.database
            or url.username != role or url.query
        ):
            raise AuthorizationDenied("Isolated target endpoint/role binding mismatch")

    def require_endpoint(self, url):
        self._require_url(url, "eaag_s03_identity")

    def require_management_endpoint(self, url):
        self._require_url(url, MANAGEMENT_ROLE)

    def require_operator_endpoint(self, url):
        self._require_url(url, "eaag_fp005_operator")

    def require_iam_endpoint(self, url):
        self._require_url(url, MANAGEMENT_ROLE)

    def _attest(self, connection):
        row = connection.exec_driver_sql(
            "SELECT task_id,cluster_id FROM acc01_target.attestation()"
        ).one()
        if tuple(row) != (self.task_id, self.cluster_id):
            raise AuthorizationDenied("Isolated target attestation mismatch")

    def _verify_role_identity(self, connection, role):
        row = connection.exec_driver_sql(
            "SELECT current_database(),session_user,current_user,"
            "current_setting('server_version_num')::integer,"
            "shobj_description(oid,'pg_database') "
            "FROM pg_database WHERE datname=current_database()"
        ).one()
        if tuple(row) != (
            self.database, role, role, SERVER_VERSION, self.marker,
        ):
            raise AuthorizationDenied("Isolated target role/database identity mismatch")
        revision = connection.exec_driver_sql(
            "SELECT version_num FROM s02_migrations.alembic_version"
        ).scalars().all()
        if revision != [self.expected_revision]:
            raise AuthorizationDenied("Isolated target migration revision mismatch")
        self._attest(connection)

    def verify_on(self, connection, *, require_management_capabilities=False):
        self._verify_role_identity(connection, "eaag_s03_identity")
        FP005TargetVerifier.verify_on(
            self, connection, require_management_capabilities=require_management_capabilities,
        )
        ready = connection.exec_driver_sql(
            "SELECT has_function_privilege(current_user,"
            "'organization.acc01_membership(text,text,text)','EXECUTE') "
            "AND has_function_privilege(current_user,"
            "'organization.acc01_active_organization_member(text,text)','EXECUTE') "
            "AND has_function_privilege(current_user,"
            "'organization.acc01_organization_status(text,text)','EXECUTE') "
            "AND has_function_privilege(current_user,"
            "'organization.acc01_workspace_lineage(text,text,text)','EXECUTE') "
            "AND has_function_privilege(current_user,"
            "'organization.acc01_organization(text,text)','EXECUTE') "
            "AND has_function_privilege(current_user,"
            "'organization.acc01_workspace(text,text,text)','EXECUTE') "
            "AND has_function_privilege(current_user,"
            "'governance.acc01_roles(text,text,text)','EXECUTE') "
            "AND has_function_privilege(current_user,"
            "'governance.acc01_workspace_roles(text,text,text)','EXECUTE') "
            "AND has_function_privilege(current_user,"
            "'organization.acc01_principal_discovery(text,text,text,integer,integer)','EXECUTE') "
            "AND NOT has_function_privilege(current_user,"
            "'identity.acc01_active_human_summary(text)','EXECUTE') "
            "AND NOT has_function_privilege(current_user,"
            "'governance.fp005_issue_management_approval_bound("
            "text,text,text,text,text,text,text,text,text,text,text,text,text,timestamptz,timestamptz)',"
            "'EXECUTE')"
        ).scalar_one()
        if ready is not True:
            raise AuthorizationDenied("Isolated Identity read envelope unavailable")
        verify_iam_permission_envelope(connection)
        from eaag_persistence.iam_authorization_envelope import verify_iam_authorization_envelope
        verify_iam_authorization_envelope(connection)

    def verify_management_profile(self, connection):
        self._verify_role_identity(connection, MANAGEMENT_ROLE)
        FP005TargetVerifier.verify_management_profile(self, connection)
        hierarchy = connection.exec_driver_sql(
            "SELECT has_function_privilege(current_user,"
            "'governance.acc01_execute_workspace_create("
            "text,text,text,text,text,text,text,text,text,text,text,text,text,text,text,"
            "timestamptz,text,text,text)','EXECUTE') "
            "AND has_function_privilege(current_user,"
            "'governance.acc01_execute_workspace_create_initial_admin("
            "text,text,text,text,text,text,text,text,text,text,text,text,text,text,text,"
            "text,text,text,timestamptz,text,text,text,text,text)','EXECUTE')"
        ).scalar_one()
        if hierarchy is not True:
            raise AuthorizationDenied("Isolated management hierarchy capability unavailable")

    def verify_iam_on(self, connection):
        self._verify_role_identity(connection, MANAGEMENT_ROLE)
        required = connection.exec_driver_sql(
            "SELECT has_function_privilege(current_user,'governance.iam_p01_execute(text,jsonb,jsonb,jsonb,text)','EXECUTE') "
            "AND has_function_privilege(current_user,'identity.iam_p01_authenticate(text)','EXECUTE') "
            "AND has_function_privilege(current_user,'identity.iam_p01_directory(text,text,jsonb)','EXECUTE') "
            "AND has_function_privilege(current_user,'identity.iam_p01_read(text,text,text,text,text)','EXECUTE') "
            "AND has_function_privilege(current_user,'organization.iam_p01_eligible_scopes(text,text,text,text,integer,integer)','EXECUTE') "
            "AND has_function_privilege(current_user,'governance.iam_p01_facts(text,text,text)','EXECUTE') "
            "AND NOT has_table_privilege(current_user,'identity.iam_operation_receipts','SELECT') "
            "AND NOT has_table_privilege(current_user,'governance.iam_p01_platform_authorities','SELECT') "
            "AND NOT has_table_privilege(current_user,'governance.iam_p01_admissions','SELECT')"
        ).scalar_one()
        if required is not True:
            raise AuthorizationDenied("Isolated IAM 008 bounded capabilities unavailable")
        verify_iam_permission_envelope(connection)
        from eaag_persistence.iam_authorization_envelope import verify_iam_authorization_envelope
        verify_iam_authorization_envelope(connection)


"""Additive demo attestation; historical target lists/verifiers stay unchanged."""

import re
from dataclasses import dataclass

from eaag_domain.errors import AuthorizationDenied, InvalidValue
from eaag_persistence.fp005_target import FP005TargetVerifier
from sqlalchemy import URL

DEMO_PORT = 55489
DEMO_DATABASE = "eaag_acc01_demo"
DEMO_MARKER = "eaag-acc01-task-owned-demo-v1"
DEMO_REVISION = "acc01_004"
UX_R02_REVISION = "acc01_005"
RETAINED_CLUSTER = "7720300443366457382"


def make_role_url(role, password):
    """Build a fixed numeric-loopback demo URL without logging credentials."""
    if role not in {
        "eaag_s03_identity", "eaag_fp005_management", "eaag_fp005_operator",
    }:
        raise AuthorizationDenied("Dedicated ACC-01 database role required")
    return URL.create(
        "postgresql+psycopg", username=role, password=password,
        host="127.0.0.1", port=DEMO_PORT, database=DEMO_DATABASE,
    )


@dataclass(frozen=True)
class DemoTargetVerifier(FP005TargetVerifier):
    task_id: str = ""
    cluster_id: str = ""

    def __post_init__(self):
        if (
            self.port != DEMO_PORT or self.expected_revision not in {DEMO_REVISION, UX_R02_REVISION}
            or re.fullmatch(r"acc01-[a-f0-9]{32}", self.task_id) is None
            or not self.cluster_id.isdigit() or self.cluster_id == RETAINED_CLUSTER
        ):
            raise InvalidValue("Explicit task-owned ACC-01 target attestation required")

    @property
    def database(self):
        return DEMO_DATABASE

    @property
    def marker(self):
        return DEMO_MARKER

    @property
    def profile(self):
        return "acc01-demo-v1"

    def _attest(self, connection):
        row = connection.exec_driver_sql(
            "SELECT task_id,cluster_id FROM acc01_target.attestation()"
        ).one()
        if tuple(row) != (self.task_id, self.cluster_id):
            raise AuthorizationDenied("ACC-01 task/cluster attestation mismatch")

    def verify_on(self, connection, *, require_management_capabilities=False):
        super().verify_on(connection, require_management_capabilities=require_management_capabilities)
        self._attest(connection)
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
            "AND NOT has_function_privilege(current_user,"
            "'governance.fp005_issue_management_approval_bound("
            "text,text,text,text,text,text,text,text,text,text,text,text,text,timestamptz,timestamptz)',"
            "'EXECUTE')"
        ).scalar_one()
        if ready is not True:
            raise AuthorizationDenied("ACC-01 bounded hierarchy read envelope unavailable")
        if self.expected_revision == UX_R02_REVISION:
            discovery = connection.exec_driver_sql(
                "SELECT has_function_privilege(current_user,"
                "'organization.acc01_principal_discovery(text,text,text,integer,integer)','EXECUTE') "
                "AND NOT has_function_privilege(current_user,"
                "'identity.acc01_active_human_summary(text)','EXECUTE') "
                "AND NOT EXISTS(SELECT 1 FROM pg_proc p CROSS JOIN LATERAL "
                "aclexplode(coalesce(p.proacl,acldefault('f',p.proowner))) a "
                "WHERE p.oid IN (to_regprocedure('organization.acc01_principal_discovery(text,text,text,integer,integer)'),"
                "to_regprocedure('identity.acc01_active_human_summary(text)')) "
                "AND a.grantee=0 AND a.privilege_type='EXECUTE')"
            ).scalar_one()
            if discovery is not True:
                raise AuthorizationDenied("ACC-01 principal discovery read envelope unavailable")

    def verify_management_profile(self, connection):
        super().verify_management_profile(connection)
        self._attest(connection)
        hierarchy = connection.exec_driver_sql(
            "SELECT has_function_privilege(current_user,"
            "'governance.acc01_execute_workspace_create("
            "text,text,text,text,text,text,text,text,text,text,text,text,text,text,text,"
            "timestamptz,text,text,text)','EXECUTE') "
            "AND has_function_privilege(current_user,"
            "'governance.acc01_execute_workspace_create_initial_admin("
            "text,text,text,text,text,text,text,text,text,text,text,text,text,text,text,"
            "text,text,text,timestamptz,text,text,text,text,text)','EXECUTE') "
            "AND NOT has_function_privilege('eaag_fp005_operator',"
            "'governance.acc01_execute_workspace_create_initial_admin("
            "text,text,text,text,text,text,text,text,text,text,text,text,text,text,text,"
            "text,text,text,timestamptz,text,text,text,text,text)','EXECUTE')"
        ).scalar_one()
        if hierarchy is not True:
            raise AuthorizationDenied("ACC-01 hierarchy management capability unavailable")

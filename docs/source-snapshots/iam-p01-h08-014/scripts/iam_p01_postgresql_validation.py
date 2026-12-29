"""Owner-only isolated PostgreSQL P01 smoke/negative validation.

Runs only against an explicitly attested disposable task-owned 008 target; never
uses the retained database. It verifies preservation, least-privilege envelope,
Audit capacity admission and denied direct-table/identity access. Full parity,
HTTP/restart journeys are covered by the Owner runner contract tests.
"""
import argparse
import json
import re
import sys
from pathlib import Path

from sqlalchemy import URL, text
from sqlalchemy.exc import DBAPIError

from acc01_iam_p01_upgrade import (
    envelope, preservation_snapshot, require, verify_target,
)
from acc01_migrate import _engine, read_secret, require_attestation
from eaag_persistence.acc01_diagnostics import safe_sqlstate
from iam_p01_preparation import audit_executor
from eaag_persistence.acc01_target import (
    DEMO_DATABASE, DEMO_PORT, IAM_P01_REVISION, IamP01TargetVerifier,
)
from eaag_persistence.iam_capacity import admit_iam_workload


def _attestation(raw):
    if raw.get("profile") == "nexus-isolated-validation-v1":
        require(
            raw.get("schemaVersion") == "iam-p01-isolated-attestation-v1"
            and re.fullmatch(r"nexus-val-[a-f0-9]{32}", raw.get("taskId", "")) is not None
            and raw.get("database") == "nexus_val_" + raw["taskId"].removeprefix("nexus-val-")
            and raw.get("marker") == "nexus-validation:" + raw["taskId"]
            and raw.get("revision") == IAM_P01_REVISION
            and raw.get("productionAllowed") is False
            and raw.get("ownerRole") == "nexus_validation_owner"
            and raw.get("ownerSecret") == "bootstrap"
            and raw.get("runtimeRoles") == ["eaag_s03_identity", "eaag_fp005_management", "eaag_fp005_operator"],
            "invalid isolated P01 attestation",
        )
        return raw, "bootstrap"
    return require_attestation(raw), "provisioner_password"


def _verify_isolated(connection, attestation):
    row = connection.exec_driver_sql("""
        SELECT current_database(),session_user,current_user,
         current_setting('server_version_num')::integer,current_setting('port')::integer,
         current_setting('listen_addresses'),shobj_description(oid,'pg_database'),
         (SELECT system_identifier::text FROM pg_control_system()),
         (SELECT task_id FROM acc01_target.installation)
        FROM pg_database WHERE datname=current_database()
    """).one()
    require(tuple(row) == (
        attestation["database"], "nexus_validation_owner", "nexus_validation_owner", 170007,
        5432, "*", attestation["marker"], attestation["clusterId"],
        attestation["taskId"],
    ), "isolated target attestation mismatch")
    require(connection.exec_driver_sql(
        "SELECT version_num FROM s02_migrations.alembic_version"
    ).scalars().all() == [IAM_P01_REVISION], "isolated exact revision required")


class IsolatedIamVerifier:
    def __init__(self, attestation):
        self.attestation = attestation

    def require_iam_endpoint(self, url):
        require(
            url.drivername == "postgresql+psycopg" and url.host == "127.0.0.1"
            and url.port == self.attestation["port"]
            and url.database == self.attestation["database"]
            and url.username == "eaag_fp005_management" and not url.query,
            "invalid isolated IAM management endpoint",
        )

    def verify_iam_on(self, connection):
        self.require_role_connection(connection)
        envelope(connection)
        from eaag_persistence.iam_authorization_envelope import verify_iam_authorization_envelope
        verify_iam_authorization_envelope(connection)
        priv = connection.exec_driver_sql(
            "SELECT has_function_privilege(current_user,'governance.iam_p01_execute(text,jsonb,jsonb,jsonb,text)','EXECUTE') "
            "AND has_function_privilege(current_user,'identity.iam_p01_authenticate(text)','EXECUTE') "
            "AND has_function_privilege(current_user,'identity.iam_p01_directory(text,text,jsonb)','EXECUTE') "
            "AND has_function_privilege(current_user,'identity.iam_p01_read(text,text,text,text,text)','EXECUTE')"
        ).scalar_one()
        require(priv is True, "isolated IAM capabilities unavailable")

    def require_role_connection(self, connection):
        row = connection.exec_driver_sql("""
            SELECT current_database(),session_user,current_user,
             shobj_description(oid,'pg_database')
            FROM pg_database WHERE datname=current_database()
        """).one()
        require(tuple(row) == (
            self.attestation["database"], "eaag_fp005_management", "eaag_fp005_management",
            self.attestation["marker"],
        ), "isolated IAM connection mismatch")
        require(connection.exec_driver_sql(
            "SELECT version_num FROM s02_migrations.alembic_version"
        ).scalars().all() == [IAM_P01_REVISION], "isolated IAM revision required")
        require(connection.exec_driver_sql(
            "SELECT task_id,cluster_id FROM acc01_target.attestation()"
        ).all() == [(self.attestation["taskId"], self.attestation["clusterId"])], "isolated IAM attestation")


def _audit_digest(event_id, now, action, event_type, scope, principal_id, resource_id):
    from eaag_domain.audit import (
        ActorResolution, AuditEvent, AuditResource, EventType, Outcome, compute_digest,
    )
    from eaag_domain.values import PrincipalReference, PrincipalType
    event = AuditEvent(
        event_id, EventType(event_type), now, scope, action, Outcome.SUCCEEDED, "iam-p01",
        event_id, event_id, "internal", ActorResolution.AUTHENTICATED,
        principal=PrincipalReference(principal_id, PrincipalType.HUMAN_USER),
        resource=AuditResource(resource_id, "principal"),
    )
    return compute_digest(event)


def _enrollment_snapshot(engine, subject):
    with engine.connect() as connection:
        connection.exec_driver_sql("SET TRANSACTION READ ONLY")
        return dict(connection.execute(text(
            "SELECT (SELECT count(*) FROM governance.iam_p01_platform_authorities "
            "WHERE principal_id=:subject) AS authorities,"
            "(SELECT count(*) FROM audit.events) AS events,"
            "(SELECT count(*) FROM audit.outbox) AS outbox,"
            "(SELECT head_sequence FROM audit.platform_chain_state WHERE singleton) AS head_sequence,"
            "(SELECT head_digest FROM audit.platform_chain_state WHERE singleton) AS head_digest,"
            "(SELECT count(*) FROM organization.organization_memberships) AS organization_memberships,"
            "(SELECT count(*) FROM organization.workspace_memberships) AS workspace_memberships,"
            "(SELECT count(*) FROM governance.assignments) AS assignments"
        ), {"subject": subject}).mappings().one())


def _require_enrollment_rollback(before, after):
    require(before["authorities"] == 0 and after == before,
            "enrollment-authority-audit-outbox-rollback")


def _enrollment_regressions(provisioner, operator_engine, identity_engine, management_engine,
                            operator, subject, event_id, occurred, prefix):
    """Protected Owner fixture tests; caller already proves isolated target."""
    rollback_subject, nonhuman = prefix + "rollback", prefix + "nonhuman"
    with provisioner.begin() as connection:
        for principal, kind in ((rollback_subject, "human-user"), (nonhuman, "service-account")):
            connection.execute(text(
                "INSERT INTO identity.principals(principal_id,principal_type,display_name,status,version) "
                "VALUES(:id,:kind,'Enrollment regression fixture','active',1)"
            ), {"id": principal, "kind": kind})
    with provisioner.connect() as connection:
        connection.exec_driver_sql("SET TRANSACTION READ ONLY")
        require(connection.execute(text(
            "SELECT EXISTS(SELECT 1 FROM governance.iam_p01_platform_authorities "
            "WHERE principal_id=:subject AND operator_id=:operator AND status='active') "
            "AND EXISTS(SELECT 1 FROM audit.events e JOIN audit.outbox o USING(audit_event_id) "
            "WHERE e.audit_event_id=:event AND e.principal_id=:operator AND e.resource_id=:subject "
            "AND e.action='identity.management.enroll' AND e.outcome='succeeded' "
            "AND o.delivery_state='pending')"
        ), {"subject": subject, "operator": operator, "event": event_id}).scalar_one() is True,
                "authorized-enrollment-authority-audit-outbox")
    statement = text(
        "SELECT governance.iam_p01_enroll_platform(:op,:subject,:assignment,:event,:occurred,:digest)"
    )
    parameters = {
        "op": operator, "subject": rollback_subject, "assignment": prefix + "rollback-auth",
        "event": event_id, "occurred": occurred, "digest": "a" * 64,
    }
    before = _enrollment_snapshot(provisioner, rollback_subject)
    for engine, overrides, serializable, state in (
        (identity_engine, {}, True, "42501"),
        (management_engine, {}, True, "42501"),
        (operator_engine, {"subject": operator}, True, "42501"),
        (operator_engine, {"subject": nonhuman}, True, "42501"),
        (operator_engine, {}, False, "42501"),
        # Valid subject and identifiers cause the provisional authority INSERT.
        # Reusing a committed event with different resource/digest then fails in
        # the canonical Audit participant, proving transitive atomic rollback.
        (operator_engine, {}, True, "23505"),
    ):
        try:
            with engine.begin() as connection:
                connection.exec_driver_sql(
                    "SET TRANSACTION ISOLATION LEVEL " +
                    ("SERIALIZABLE" if serializable else "READ COMMITTED")
                )
                connection.execute(statement, {**parameters, **overrides})
        except DBAPIError as error:
            require(safe_sqlstate(error) == state, "enrollment-regression-unexpected-sqlstate")
        else:
            require(False, "unauthorized-or-failed-audit-enrollment-committed")
        _require_enrollment_rollback(before, _enrollment_snapshot(provisioner, rollback_subject))
    from eaag_persistence.platform_history import verify_platform_history_with_executor
    with identity_engine.connect() as connection:
        connection.exec_driver_sql("SET TRANSACTION READ ONLY")
        require(verify_platform_history_with_executor(connection.execute).complete,
                "enrollment-canonical-history")
    return {"authorizedEnrollmentAudited": True, "unauthorizedEnrollmentDenied": True,
            "selfAndNonHumanEnrollmentDenied": True, "wrongIsolationDenied": True,
            "authorityAuditOutboxAtomicRollback": True, "enrollmentChainVerified": True}


def run_application_scenarios(provisioner, management_engine, operator_engine, identity_engine,
                              secrets_dir, attestation, tokens, verifier_factory, fixture_engine):
    """Actual durable application-root journey on a disposable 008 target."""
    from datetime import UTC, datetime
    from uuid import uuid4
    from eaag_application.identity.management import IdentityCommand, IdentityManagement
    from eaag_domain.errors import AuthorizationDenied, InvariantViolation
    from eaag_domain.governance import Scope
    from eaag_domain.identity import IdentityPreferences, SecretText
    from eaag_domain.values import BusinessTimezone, ConcurrencyVersion, OrganizationId, WorkspaceId

    prefix = "iv-" + attestation["taskId"].removeprefix("nexus-val-") + "-" + uuid4().hex[:10]
    actor, person, org = prefix + "actor", prefix + "person", prefix + "org"
    operator = prefix + "operator"
    event_time = datetime.now(UTC)
    token = tokens.new()
    digest = tokens.digest(token)
    with fixture_engine.begin() as connection:
        connection.exec_driver_sql("SET TRANSACTION ISOLATION LEVEL SERIALIZABLE")
        for pid, name in ((operator, "Validation Operator"), (actor, "Validation Actor")):
            connection.execute(text(
                "INSERT INTO identity.principals(principal_id,principal_type,display_name,status,version) "
                "VALUES(:id,'human-user',:name,'active',1)"
            ), {"id": pid, "name": name})
        connection.execute(text(
            "INSERT INTO identity.credentials(principal_id,verifier,version,revoked) "
            "VALUES(:id,'$argon2id$validation-fixture',1,false)"
        ), {"id": actor})
        connection.execute(text("""
            INSERT INTO identity.sessions(digest,session_id,principal_id,credential_version,
             issuer,audience,issued_at,expires_at,idle_expires_at)
            VALUES(:digest,:sid,:actor,1,'eaag-local-isolated','eaag-isolated',
             transaction_timestamp()-interval '1 minute',transaction_timestamp()+interval '1 hour',
             transaction_timestamp()+interval '30 minutes')
        """), {"digest": digest, "sid": prefix + "session", "actor": actor})
        connection.execute(text("""
            INSERT INTO organization.organizations(organization_id,name,owner_id,owner_type,
             status,version,created_at,updated_at,business_timezone,locale)
            VALUES(:org,'Validation Org',:actor,'human-user','active',1,
             transaction_timestamp(),transaction_timestamp(),'UTC','en')
        """), {"org": org, "actor": actor})
        for pid in (actor,):
            connection.execute(text(
                "INSERT INTO organization.organization_memberships(organization_id,principal_id,status,version) "
                "VALUES(:org,:pid,'active',1)"
            ), {"org": org, "pid": pid})
        role = prefix + "role"
        connection.execute(text(
            "INSERT INTO governance.roles(organization_id,role_id,name,scope_type,workspace_id,version) "
            "VALUES(:org,:role,'Validation membership admin','organization',NULL,1)"
        ), {"org": org, "role": role})
        connection.execute(text(
            "INSERT INTO governance.role_permissions(organization_id,role_id,permission_id,scope_type) "
            "VALUES(:org,:role,'membership.manage','organization'),"
            "(:org,:role,'organization.identity.activity.read','organization')"
        ), {"org": org, "role": role})
        connection.execute(text(
            "INSERT INTO governance.assignments(organization_id,assignment_id,principal_id,principal_type,"
            "role_id,scope_type,workspace_id,version,status,inheritance_scope) "
            "VALUES(:org,:assignment,:actor,'human-user',:role,'organization',NULL,1,'active','self')"
        ), {"org": org, "assignment": prefix + "assign", "actor": actor, "role": role})
        # H06: same workspace IDs in two Organizations; the foreign ancestor is
        # suspended. Exercise the real owning capability under FORCE RLS, not a
        # Python model of the recursive query.
        foreign_org = prefix + "foreign"
        connection.execute(text(
            "INSERT INTO organization.organizations(organization_id,name,owner_id,owner_type,"
            "status,version,created_at,updated_at,business_timezone,locale) "
            "VALUES(:org,'Foreign validation org',:owner,'human-user','active',1,"
            "transaction_timestamp(),transaction_timestamp(),'UTC','en')"
        ), {"org": foreign_org, "owner": operator})
        root_ws, child_ws = prefix + "root", prefix + "child"
        for selected_org in (org, foreign_org):
            for ws_id, parent, status in (
                (root_ws, None, "active" if selected_org == org else "suspended"),
                (child_ws, root_ws, "active"),
            ):
                connection.execute(text(
                    "INSERT INTO organization.workspaces(workspace_id,organization_id,parent_workspace_id,"
                    "name,owner_id,owner_type,status,version,created_at,updated_at,business_timezone,policy_refs) "
                    "VALUES(:ws,:org,:parent,'Hierarchy validation',:owner,'human-user',:status,1,"
                    "transaction_timestamp(),transaction_timestamp(),NULL,'[]'::jsonb)"
                ), {"ws": ws_id, "org": selected_org, "parent": parent,
                    "owner": actor if selected_org == org else operator, "status": status})
    with provisioner.connect() as connection:
        connection.exec_driver_sql("SET TRANSACTION READ ONLY")
        for selected_org, workspace, expected in (
            (org, root_ws, True), (org, child_ws, True),
            (foreign_org, child_ws, False), (org, prefix + "missing", False),
        ):
            require(connection.execute(text(
                "SELECT organization.iam_p01_workspace_effective(:org,:ws)"
            ), {"org": selected_org, "ws": workspace}).scalar_one() is expected,
                    "h06-ancestor-and-tenant-eligibility")
    enroll_event = "ev" + uuid4().hex[:20]
    enroll_digest = _audit_digest(
        enroll_event, event_time, "identity.management.enroll", "role-assignment",
        Scope("platform"), operator, actor,
    )
    with operator_engine.begin() as connection:
        connection.exec_driver_sql("SET TRANSACTION ISOLATION LEVEL SERIALIZABLE")
        connection.execute(text(
            "SELECT governance.iam_p01_enroll_platform(:op,:sub,:assignment,:event,:when,:digest)"
        ), {"op": operator, "sub": actor, "assignment": prefix + "auth",
             "event": enroll_event, "when": event_time, "digest": enroll_digest})
    enrollment_result = _enrollment_regressions(
        provisioner, operator_engine, identity_engine, management_engine,
        operator, actor, enroll_event, event_time, prefix,
    )

    from eaag_identity_adapters.security import Argon2Passwords
    from eaag_policy_engine.reference import ReferenceEvaluator
    from eaag_application.identity.service import PasswordPolicy
    from eaag_persistence.iam_postgresql import PostgreSQLIdentityManagementStore

    class Clock:
        def now(self):
            return datetime.now(UTC)
    token_tools = tokens
    class StubService:
        passwords = Argon2Passwords()
        tokens = token_tools
        policy = PasswordPolicy(frozenset({"validation-only-password"}))
        clock = Clock()

    store = PostgreSQLIdentityManagementStore(
        StubService(), ReferenceEvaluator(), tokens, StubService.clock,
        engine=management_engine, verifier=verifier_factory(),
    )
    service = IdentityManagement(store, StubService())
    created = service.execute(token, IdentityCommand(
        "op" + uuid4().hex[:16], "identity.create", Scope("platform"), person, None,
        __import__("eaag_domain.values", fromlist=["ResourceName"]).ResourceName("Validation Person"),
        None, None,
    ), SecretText("validation-password-long-enough"))
    require(created["outcome"] == "committed" and created["version"] == 1)
    tenant_before = _enrollment_snapshot(provisioner, person)
    denied_scopes = (
        Scope("organization", OrganizationId(foreign_org)),
        Scope("workspace", OrganizationId(foreign_org), WorkspaceId(child_ws)),
        Scope("workspace", OrganizationId(org), WorkspaceId(child_ws)),
    )
    for denied_scope in denied_scopes:
        try:
            service.execute(token, IdentityCommand(
                "op" + uuid4().hex[:16], "membership.add", denied_scope, person, None,
            ))
        except AuthorizationDenied:
            pass
        else:
            require(False, "foreign-or-ungranted-workspace-membership-authorized")
    tenant_after = _enrollment_snapshot(provisioner, person)
    require(all(tenant_before[key] == tenant_after[key] for key in (
        "authorities", "organization_memberships", "workspace_memberships", "assignments",
    )), "foreign-tenant-authority-or-membership-mutated")
    require(tenant_after["events"] == tenant_before["events"] + len(denied_scopes)
            and tenant_after["outbox"] == tenant_before["outbox"] + len(denied_scopes),
            "foreign-tenant-denial-audit-required")
    detail = service.read(token, Scope("platform"), person, "identity.read")
    require(detail["principalId"] == person and detail["membershipStatus"] is None,
            "h06-platform-detail-null-membership")
    # Reconstitute root/store: durable receipt and lifecycle survive a new connection.
    store2 = PostgreSQLIdentityManagementStore(
        StubService(), ReferenceEvaluator(), tokens, StubService.clock,
        engine=management_engine, verifier=verifier_factory(),
    )
    service2 = IdentityManagement(store2, StubService())
    reconciled = service2.reconcile(token, Scope("platform"), created["operationId"], "identity.create")
    require(reconciled == created)
    changed = service2.execute(token, IdentityCommand(
        "op" + uuid4().hex[:16], "identity.update", Scope("platform"), person,
        ConcurrencyVersion(1),
        __import__("eaag_domain.values", fromlist=["ResourceName"]).ResourceName("Updated Person"),
        None, IdentityPreferences("fa", BusinessTimezone("Asia/Tehran")),
    ))
    require(changed["version"] == 2)
    activity = service2.read(token, Scope("platform"), person, "identity.activity.read")
    require(any(row["action"] == "identity.create" for row in activity["items"]),
            "h08-authorized-platform-activity")
    disabled = service2.execute(token, IdentityCommand(
        "op" + uuid4().hex[:16], "identity.suspend", Scope("platform"), person,
        ConcurrencyVersion(2),
    ))
    require(disabled["version"] == 3)
    enabled = service2.execute(token, IdentityCommand(
        "op" + uuid4().hex[:16], "identity.reactivate", Scope("platform"), person,
        ConcurrencyVersion(3),
    ))
    require(enabled["version"] == 4)
    with provisioner.connect() as connection:
        require(connection.execute(text(
            "SELECT business_timezone FROM identity.principals WHERE principal_id=:id"
        ), {"id": person}).scalar_one() == "Asia/Tehran", "008-lifecycle-preserves-nondefault-timezone")
    # Admission is operator-bound and membership is independent of role assignment.
    admit_event = "ev" + uuid4().hex[:20]
    admit_digest = _audit_digest(
        admit_event, event_time, "identity.subject.admit", "principal-change",
        Scope("organization", OrganizationId(org)), operator, person,
    )
    with operator_engine.begin() as connection:
        connection.exec_driver_sql("SET TRANSACTION ISOLATION LEVEL SERIALIZABLE")
        connection.execute(text(
            "SELECT governance.iam_p01_admit_subject(:op,:actor,:org,:subject,:event,:when,:digest)"
        ), {"op": operator, "actor": actor, "org": org, "subject": person,
            "event": admit_event, "when": event_time, "digest": admit_digest})
    member = service2.execute(token, IdentityCommand(
        "op" + uuid4().hex[:16], "membership.add", Scope("organization", OrganizationId(org)),
        person, None,
    ))
    require(member["version"] == 1)
    with fixture_engine.begin() as connection:
        connection.exec_driver_sql("SET TRANSACTION ISOLATION LEVEL SERIALIZABLE")
        connection.execute(text(
            "INSERT INTO organization.workspace_memberships"
            "(organization_id,workspace_id,principal_id,status,version)"
            " VALUES(:org,:ws,:actor,'active',1)"
        ), {"org": org, "ws": child_ws, "actor": actor})
        connection.execute(text(
            "INSERT INTO governance.roles(organization_id,role_id,name,scope_type,workspace_id,version)"
            " VALUES(:org,:role,'Workspace fixture','workspace',:ws,1)"
        ), {"org": org, "role": prefix + "wsrole", "ws": child_ws})
        connection.execute(text(
            "INSERT INTO governance.role_permissions(organization_id,role_id,permission_id,scope_type)"
            " VALUES(:org,:role,'workspace.membership.manage','workspace')"
        ), {"org": org, "role": prefix + "wsrole"})
        connection.execute(text(
            "INSERT INTO governance.assignments(organization_id,assignment_id,principal_id,principal_type,"
            "role_id,scope_type,workspace_id,status,version,inheritance_scope)"
            " VALUES(:org,:assignment,:actor,'human-user',:role,'workspace',:ws,'active',1,'self')"
        ), {"org": org, "assignment": prefix + "wsassign", "actor": actor,
            "role": prefix + "wsrole", "ws": child_ws})
    workspace_member = service2.execute(token, IdentityCommand(
        "op" + uuid4().hex[:16], "membership.add",
        Scope("workspace", OrganizationId(org), WorkspaceId(child_ws)), person, None,
    ))
    require(workspace_member["version"] == 1, "008-positive-workspace-append")
    scoped_activity = service2.read(
        token, Scope("organization", OrganizationId(org)), person, "identity.activity.read",
    )
    require(any(row["action"] == "membership.add" for row in scoped_activity["items"]),
            "h08-authorized-scoped-activity")

    # Session inventory/revocation and revoked-session enforcement.
    from eaag_persistence.identity import IdentityPostgresTransaction
    person_session = prefix + "person-session"
    person_token = tokens.new()
    from sqlalchemy import text as sql_text
    with fixture_engine.begin() as connection:
        connection.exec_driver_sql("SET TRANSACTION ISOLATION LEVEL SERIALIZABLE")
        connection.execute(sql_text("""
            INSERT INTO identity.sessions(digest,session_id,principal_id,credential_version,
             issuer,audience,issued_at,expires_at,idle_expires_at)
            VALUES(:digest,:sid,:person,1,'eaag-local-isolated','eaag-isolated',
             transaction_timestamp()-interval '1 minute',transaction_timestamp()+interval '1 hour',
             transaction_timestamp()+interval '30 minutes')
        """), {"digest": tokens.digest(person_token), "sid": person_session, "person": person})
    inventory = service2.read(token, Scope("platform"), person, "identity.sessions.read")
    require(any(row["sessionId"] == person_session and row["live"] for row in inventory["items"]))
    revoked = service2.execute(token, IdentityCommand(
        "op" + uuid4().hex[:16], "identity.sessions.revoke", Scope("platform"), person,
        ConcurrencyVersion(1), None, person_session,
    ))
    require(revoked["version"] == 2)
    with management_engine.connect() as connection:
        live = connection.execute(sql_text(
            "SELECT count(*) FROM identity.iam_p01_authenticate(:digest)"
        ), {"digest": tokens.digest(person_token)}).scalar_one()
    require(live == 0)

    # Concurrent revisioned mutations: one commit, one conflict; no duplicate receipt.
    from concurrent.futures import ThreadPoolExecutor
    from sqlalchemy.exc import DBAPIError
    def suspend_once(index):
        try:
            return ("committed", service2.execute(token, IdentityCommand(
                "op" + uuid4().hex[:16], "membership.suspend",
                Scope("organization", OrganizationId(org)), person, ConcurrencyVersion(1),
            )))
        except Exception:
            return ("rejected", None)
    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(suspend_once, (0, 1)))
    require(sorted(kind for kind, _ in outcomes) == ["committed", "rejected"])
    active = service2.execute(token, IdentityCommand(
        "op" + uuid4().hex[:16], "membership.reactivate",
        Scope("organization", OrganizationId(org)), person, ConcurrencyVersion(2),
    ))
    require(active["version"] == 3)

    # Last-required-administrator protection uses actual required coverage, not a count.
    with fixture_engine.begin() as connection:
        connection.exec_driver_sql("SET TRANSACTION ISOLATION LEVEL SERIALIZABLE")
        role_protected = prefix + "protected-role"
        connection.execute(sql_text(
            "INSERT INTO governance.roles(organization_id,role_id,name,scope_type,workspace_id,version) "
            "VALUES(:org,:role,'Protected role','organization',NULL,1)"
        ), {"org": org, "role": role_protected})
        connection.execute(sql_text(
            "INSERT INTO governance.role_permissions(organization_id,role_id,permission_id,scope_type) "
            "VALUES(:org,:role,'role.manage','organization')"
        ), {"org": org, "role": role_protected})
        connection.execute(sql_text(
            "INSERT INTO governance.assignments(organization_id,assignment_id,principal_id,principal_type,"
            "role_id,scope_type,workspace_id,version,status,inheritance_scope) "
            "VALUES(:org,:assignment,:person,'human-user',:role,'organization',NULL,1,'active','self')"
        ), {"org": org, "assignment": prefix + "protected-assign",
            "person": person, "role": role_protected})
        connection.execute(sql_text(
            "INSERT INTO governance.administrative_coverage(organization_id,permissions,coordinated) "
            "VALUES(:org,CAST('[\"role.manage\"]' AS jsonb),true) ON CONFLICT (organization_id) DO NOTHING"
        ), {"org": org})
    with provisioner.connect() as connection:
        audit_before = connection.execute(sql_text(
            "SELECT count(*) FROM audit.events"
        )).scalar_one()
    blocked = False
    try:
        service2.execute(token, IdentityCommand(
            "op" + uuid4().hex[:16], "membership.revoke",
            Scope("organization", OrganizationId(org)), person, ConcurrencyVersion(3),
        ))
    except InvariantViolation:
        blocked = True
    require(blocked)
    with provisioner.connect() as connection:
        audit_after = connection.execute(sql_text(
            "SELECT count(*) FROM audit.events"
        )).scalar_one()
    require(audit_before == audit_after)
    with provisioner.connect() as connection:
        still_active = connection.execute(sql_text(
            "SELECT status,version FROM organization.organization_memberships "
            "WHERE organization_id=:org AND principal_id=:person"
        ), {"org": org, "person": person}).one()
    require(tuple(still_active) == ("active", 3))
    from eaag_persistence.platform_history import verify_platform_history_with_executor
    with identity_engine.connect() as connection:
        connection.exec_driver_sql("SET TRANSACTION READ ONLY")
        require(verify_platform_history_with_executor(connection.execute).complete,
                "h08-final-platform-chain-integrity")
    with provisioner.connect() as connection:
        connection.exec_driver_sql("SET TRANSACTION READ ONLY")
        require(connection.exec_driver_sql(
            "SELECT NOT EXISTS(SELECT 1 FROM audit.events e LEFT JOIN audit.outbox o "
            "USING(audit_event_id) WHERE o.audit_event_id IS NULL)"
        ).scalar_one() is True, "h08-event-outbox-consistency")
    from iam_p01_008_validation import run_constraint_writer_regressions, run_fence_regressions
    constraint_writers = run_constraint_writer_regressions(identity_engine, prefix)
    dispatch_engine = _engine(URL.create(
        "postgresql+psycopg", username="eaag_s06_dispatch",
        password=read_secret(secrets_dir / "fixture_dispatch"),
        host="127.0.0.1", port=attestation["port"], database=attestation["database"],
    ))
    try:
        fence = run_fence_regressions(
            provisioner, fixture_engine, dispatch_engine, operator_engine,
            (identity_engine, management_engine, operator_engine),
            prefix, operator, actor, person,
        )
    finally:
        dispatch_engine.dispose()
    return {"created": True, "restartReceipt": True, "lifecycleVersions": [2, 3, 4],
            "membershipAdded": True, "operatorAdmission": True, "sessionRevoked": True,
            "concurrentMutationSerialized": True, "lastAdministratorProtected": True,
             "failedMutationAuditUnchanged": True, "nonRootWorkspaceEligible": True,
             "foreignSuspendedAncestorDenied": True, "platformDetailNullMembership": True,
             "foreignTenantMembershipDeniedAndAudited": True,
             "crossWorkspaceMembershipDeniedAndAudited": True,
             "platformAndScopedActivityAuthorized": True,
              "finalPlatformChainAndOutboxVerified": True,
               "workspaceMembershipAndScopedAppend": True,
               "rootLifecyclePreservesExplicitTimezone": True,
               **enrollment_result, **fence, **constraint_writers}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--owner-run", action="store_true", required=True)
    parser.add_argument("--attestation", required=True)
    parser.add_argument("--secrets", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--approved-audit-body-sha256", required=True)
    parser.add_argument("--approved-authorization-bodies-sha256", required=True)
    parser.add_argument("--approved-max-database-bytes", required=True, type=int)
    args = parser.parse_args()
    engines = []
    outcome = "not_started"
    try:
        attestation_path = Path(args.attestation).absolute()
        require(attestation_path.is_file() and not attestation_path.is_symlink(),
                "008-regular-attestation-required")
        raw_attestation = json.loads(attestation_path.read_text("utf-8"))
        attestation, owner_secret_name = _attestation(raw_attestation)
        isolated = raw_attestation.get("profile") == "nexus-isolated-validation-v1"
        require(isolated, "008-behavioral-suite-requires-new-isolated-target")
        from iam_p01_isolated_owner import IsolatedRun, p01_candidate_identity
        from iam_p01_authorization_successor import H08_FAILED_RUN
        from iam_p01_permission_successor import PRESERVED_RUNS
        from isolated_validation_docker import verify_all
        run = IsolatedRun(attestation_path.parent)
        require(run.value["runId"] not in PRESERVED_RUNS | {H08_FAILED_RUN}
                and run.value["candidateSha256"] == p01_candidate_identity()
                and run.value.get("revision") == "acc01_008"
                and run.value.get("prepareCheckpoint") in {"artifacts-published", "upgraded-to-008"},
                "008-new-current-prepared-run-required")
        require(attestation_path == run.directory / "attestation.json"
                and Path(args.secrets).absolute() == run.credentials
                and attestation["candidateSha256"] == run.value["candidateSha256"]
                and all(attestation[key] == run.value[key] for key in
                        ("database", "port", "clusterId", "marker"))
                and attestation["taskId"] == run.value["runId"],
                "008-behavioral-run-binding")
        verify_all(run.value)
        run.reattest()
        output = Path(args.output)
        require(not output.exists() and not output.is_symlink() and output.parent.is_dir())
        secret_dir = Path(args.secrets)
        require(secret_dir.is_dir() and not secret_dir.is_symlink())
        database = attestation["database"] if isolated else DEMO_DATABASE
        port = attestation["port"] if isolated else DEMO_PORT
        owner_role = "nexus_validation_owner" if isolated else "acc01_provisioner"
        secret_names = (
            {"identity": "eaag_s03_identity", "management": "eaag_fp005_management", "operator": "eaag_fp005_operator"}
            if isolated else {"identity": "identity_password", "management": "management_password", "operator": "operator_password"}
        )
        owner_engine = _engine(URL.create(
            "postgresql+psycopg", username=owner_role,
            password=read_secret(secret_dir / owner_secret_name),
            host="127.0.0.1", port=port, database=database,
        ))
        engines.append(owner_engine)
        identities = {}
        for role, name in (
            ("eaag_s03_identity", "identity"),
            ("eaag_fp005_management", "management"),
            ("eaag_fp005_operator", "operator"),
        ):
            value = _engine(URL.create(
                "postgresql+psycopg", username=role,
                password=read_secret(secret_dir / secret_names[name]),
                host="127.0.0.1", port=port, database=database,
            ))
            engines.append(value)
            identities[name] = value
        with owner_engine.connect() as connection:
            if isolated:
                _verify_isolated(connection, attestation)
            else:
                verify_target(connection, attestation, IAM_P01_REVISION)
            before = preservation_snapshot(connection)
            envelope(connection)
            from iam_p01_authorization_contracts import authorization_body_review
            require(authorization_body_review(connection)["authorizationBodiesSha256"]
                    == args.approved_authorization_bodies_sha256, "008-owner-body-review-required")
            with identities["identity"].connect() as history:
                history.exec_driver_sql("SET TRANSACTION READ ONLY")
                require(tuple(history.exec_driver_sql(
                    "SELECT current_database(),session_user,current_user"
                ).one()) == (database, "eaag_s03_identity", "eaag_s03_identity"),
                        "capacity-history-identity")
                require(history.exec_driver_sql(
                    "SELECT task_id,cluster_id FROM acc01_target.attestation()"
                ).all() == [(attestation["taskId"], attestation["clusterId"])],
                        "capacity-history-target")
                capacity = admit_iam_workload(
                    audit_executor(connection, history),
                    target_verified=True, planned_events=64,
                    approved_function_body_sha256=args.approved_audit_body_sha256,
                    approved_max_database_bytes=args.approved_max_database_bytes,
                )
            require(preservation_snapshot(connection) == before)
        denied = []
        for name in ("identity", "management"):
            with identities[name].connect() as connection:
                transaction = connection.begin()
                try:
                    connection.execute(text("SELECT count(*) FROM identity.iam_operation_receipts")).scalar_one()
                    raise AssertionError(name + " direct receipt select unexpectedly allowed")
                except DBAPIError as error:
                    require(safe_sqlstate(error) == "42501", name + " privilege denial missing")
                    denied.append(name + ":receipt-select-denied")
                finally:
                    transaction.rollback()
        with identities["management"].connect() as connection:
            transaction = connection.begin()
            try:
                connection.execute(text(
                    "SELECT governance.iam_p01_execute(repeat('0',64),NULL,NULL,"
                    "CAST('{}' AS jsonb),NULL)"
                ))
                raise AssertionError("missing session unexpectedly accepted")
            except DBAPIError as error:
                require(safe_sqlstate(error) in {"42501", "23514"}, "missing session denial missing")
                denied.append("management:unauthenticated-root-denied")
            finally:
                transaction.rollback()
        from eaag_identity_adapters.security import OpaqueTokens
        verifier_factory = (
            (lambda: IsolatedIamVerifier(attestation)) if isolated else
            (lambda: IamP01TargetVerifier(DEMO_PORT, IAM_P01_REVISION,
                                          attestation["taskId"], attestation["clusterId"]))
        )
        from iam_p01_008_validation import fixture_engines
        fixture_engine, dispatcher_engine = fixture_engines(owner_engine, secret_dir, attestation)
        engines.extend((fixture_engine, dispatcher_engine))
        scenarios = run_application_scenarios(
            owner_engine, identities["management"], identities["operator"],
            identities["identity"], secret_dir, attestation, OpaqueTokens(), verifier_factory, fixture_engine,
        )
        with output.open("x", encoding="utf-8") as stream:
            json.dump({
                "schemaVersion": "acc01-iam-p01-pg-validation-v1", "status": "passed",
                "taskId": attestation["taskId"], "clusterId": attestation["clusterId"],
                "revision": IAM_P01_REVISION, "preservationVerified": True,
                "capabilityEnvelopeVerified": True, "negativeChecks": denied,
                "auditCapacity": capacity, "applicationScenarios": scenarios,
                "productionAllowed": False,
            }, stream, indent=2)
            stream.write("\n")
        outcome = "passed"
    except Exception as error:
        from iam_p01_preparation import sanitized_postgresql_diagnostic
        print(json.dumps({"schemaVersion": "iam-p01-pg-failure-v1",
                          "diagnostic": sanitized_postgresql_diagnostic(error),
                          "productionAllowed": False}), file=sys.stderr)
        print("ACC-01-IAM-P01 PostgreSQL validation diagnostic; sqlstate=" +
              (safe_sqlstate(error) or "none") + "; outcome=" + outcome, file=sys.stderr)
        raise SystemExit("ACC-01-IAM-P01 PostgreSQL validation failed closed") from None
    finally:
        for engine in engines:
            try:
                engine.dispose()
            except Exception:
                pass


if __name__ == "__main__":
    main()

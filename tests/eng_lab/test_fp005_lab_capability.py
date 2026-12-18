"""Actual ENG-LAB-001 S06 CAP tests; Owner execution only, never retained targets.

Every test uses unique test-owned identifiers, explicit narrow cleanup of test-owned
business/approval rows, and untouched immutable canonical Audit history.
"""

import json
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Barrier
from uuid import uuid4

import pytest
from eaag_application.audit.approval_binding import (
    ManagementApprovalBinding,
    organization_payload,
    organization_update_payload,
    workspace_create_payload,
    workspace_update_payload,
)
from eaag_domain.audit import (
    ActorResolution,
    AuditEvent,
    AuditResource,
    EventType,
    Outcome,
    compute_digest,
)
from eaag_domain.governance import Scope
from eaag_domain.values import OrganizationId, PrincipalReference, PrincipalType
from eaag_persistence.fp005_approval import FP005ApprovalIssuer
from eaag_persistence.fp005_management_runtime import FP005ManagementExecutor
from eaag_persistence.platform_audit import reconstruct_platform_history
from fp005_capability_fixture import (
    MANIFEST_FILENAME,
    SET_CONSTRAINTS_SQL,
    delete_fixture_rows,
    manifest_payload,
    recover_fixture_manifest,
    verify_constraint_contract,
    verify_fixture_rows_absent,
)
from fp005_development_lab import CONFIG, STATE, engine, verify_db, verify_docker
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL
from sqlalchemy.exc import DBAPIError

OWNER = os.environ.get("EAAG_ENG_LAB_RUN") == "owned-fp005-s06"
pytestmark = pytest.mark.skipif(not OWNER, reason="Owned ENG-LAB-001 execution only")

PREFIX = "fp005cap"
ACTOR_ID = f"{PREFIX}-platform"
OPERATOR_ID = f"{PREFIX}-operator"
ACTOR_SESSION = "c" * 64
POLICY = "controlled-policy"
ISSUE_SQL = text(
    "SELECT governance.fp005_issue_management_approval_bound("
    ":approval,:intent,:actor,:actor_type,:operator,:subject,:operation,:org,:ws,"
    ":policy,:correlation,:payload_digest,:session,:issued,:expires)"
)


def unique(prefix):
    return f"{PREFIX}-{prefix}-{uuid4().hex[:10]}"


def profile_engine(role, key):
    verify_docker()
    value = json.loads(STATE.read_bytes())
    return create_engine(URL.create(
        "postgresql+psycopg", username=role, password=value[key],
        host=CONFIG["host"], port=CONFIG["port"], database=CONFIG["database"],
    ), echo=False, hide_parameters=True, connect_args={"connect_timeout": 5})


@pytest.fixture(scope="module")
def management_engine():
    result = profile_engine("eaag_fp005_management", "management")
    try:
        yield result
    finally:
        result.dispose()


@pytest.fixture(scope="module")
def operator_engine():
    result = profile_engine("eaag_fp005_operator", "operator")
    try:
        yield result
    finally:
        result.dispose()


@pytest.fixture(scope="module")
def identity_engine():
    result = profile_engine("eaag_s03_identity", "identity")
    try:
        yield result
    finally:
        result.dispose()


class FixtureLedger:
    """Manifest-backed exact ownership for recovery and per-test cleanup."""

    def __init__(self, path, lab):
        self.path, self.lab = path, lab
        self.records = {
            "approvals": set(), "intents": set(),
            "orgs": set(), "principals": set(),
        }
        self._write()

    def _write(self):
        payload = manifest_payload(
            cluster_id=self.lab["clusterId"], database=self.lab["database"],
            marker=self.lab["marker"], **self.records,
        )
        self.path.write_text(json.dumps(payload, sort_keys=True) + "\n", encoding="utf-8")

    @classmethod
    def recover(cls, e, lab):
        path = STATE.parent / MANIFEST_FILENAME
        if path.exists():
            try:
                recover_fixture_manifest(
                    e, path, cluster_id=lab["clusterId"], database=lab["database"],
                    marker=lab["marker"],
                )
            except (OSError, ValueError):
                raise RuntimeError(
                    "Fixture manifest unreadable; refusing recovery"
                ) from None
        return cls(path, lab)

    def add(self, **ids):
        for key, values in ids.items():
            self.records[key].update(values)
        self._write()

    def remove(self, **ids):
        for key, values in ids.items():
            self.records[key].difference_update(values)
        self._write()

    def cleanup_all(self, e):
        if any(self.records.values()):
            exact = {key: set(value) for key, value in self.records.items()}
            with e.begin() as c:
                verify_db(c)
                delete_fixture_rows(c, **exact)
                verify_fixture_rows_absent(c, **exact)
        self.records = {key: set() for key in self.records}
        self.path.unlink(missing_ok=True)


def _ensure_principal(c, principal, digest=None):
    existing = c.execute(text(
        "SELECT principal_type,status FROM identity.principals WHERE principal_id=:id"
    ), {"id": principal}).one_or_none()
    if existing is None:
        c.execute(text(
            "INSERT INTO identity.principals VALUES "
            "(:id,'human-user','Synthetic CAP principal','active',1)"
        ), {"id": principal})
        c.execute(text(
            "INSERT INTO identity.credentials VALUES "
            "(:id,'$argon2id$v=19$m=1,t=1,p=1$c2FsdA$c2FsdA',1,false)"
        ), {"id": principal})
    elif tuple(existing) != ("human-user", "active"):
        raise RuntimeError("Fixed CAP principal has unexpected retained-lab state")
    if digest:
        session_id = ACTOR_ID + "-session"
        existing_sessions = c.execute(text(
            "SELECT digest,session_id,principal_id FROM identity.sessions "
            "WHERE digest=:digest OR session_id=:sid"
        ), {"digest": digest, "sid": session_id}).all()
        if any(
            tuple(row) != (digest, session_id, principal)
            for row in existing_sessions
        ):
            raise RuntimeError("Fixed CAP session identifier has unexpected owner")
        if not existing_sessions:
            c.execute(text(
                "INSERT INTO identity.sessions(digest,session_id,principal_id,"
                "credential_version,issuer,audience,issued_at,expires_at,"
                "idle_expires_at,revoked) VALUES (:digest,:sid,:id,1,"
                "'eaag-local-isolated','eaag-isolated',now()-interval '1 minute',"
                "now()+interval '1 hour',now()+interval '30 minutes',false)"
            ), {"digest": digest, "sid": session_id, "id": principal})
        else:
            c.execute(text(
                "UPDATE identity.sessions SET issued_at=now()-interval '1 minute',"
                "expires_at=now()+interval '1 hour',idle_expires_at=now()+interval"
                " '30 minutes',revoked=false WHERE digest=:digest"
            ), {"digest": digest})


@pytest.fixture(scope="module")
def lab_identity():
    e = engine()
    try:
        with e.begin() as c:
            verify_db(c)
            cluster_id = c.execute(text(
                "SELECT system_identifier::text FROM pg_control_system()"
            )).scalar_one()
        lab = {
            "clusterId": cluster_id,
            "database": CONFIG["database"],
            "marker": CONFIG["marker"],
        }
        ledger = FixtureLedger.recover(e, lab)
        with e.begin() as c:
            verify_db(c)
            _ensure_principal(c, ACTOR_ID, ACTOR_SESSION)
            _ensure_principal(c, OPERATOR_ID)
            installation = c.execute(text(
                "SELECT initialized,principal_id FROM identity.installation"
            )).one()
            if installation[0]:
                if installation[1] != ACTOR_ID:
                    raise RuntimeError(
                        "Lab installation already belongs to another principal; "
                        "refuse to replace authoritative bootstrap state"
                    )
            else:
                c.execute(text(
                    "UPDATE identity.installation SET initialized=true,"
                    "principal_id=:actor WHERE singleton"
                ), {"actor": ACTOR_ID})
            assignment = c.execute(text(
                "SELECT principal_id FROM governance.initial_platform_assignments "
                "WHERE singleton"
            )).one_or_none()
            if assignment is None:
                c.execute(text(
                    "INSERT INTO governance.initial_platform_assignments VALUES "
                    "(true,'candidate-initial-assignment',:actor,'human-user',"
                    "'candidate-initial-platform','platform','active',1)"
                ), {"actor": ACTOR_ID})
            elif assignment[0] != ACTOR_ID:
                raise RuntimeError("Unexpected platform assignment owner")
        yield {
            "actor": ACTOR_ID, "operator": OPERATOR_ID, "session": ACTOR_SESSION,
            "clusterId": cluster_id, "ledger": ledger,
        }
        ledger.cleanup_all(e)
    finally:
        e.dispose()


class CapabilityCase:
    def __init__(self, lab_identity, management, operator):
        self.identity = lab_identity
        self.management, self.operator = management, operator
        self.approvals, self.intents, self.orgs, self.principals = set(), set(), set(), set()
        self.ledger = lab_identity["ledger"]
        self.actor = PrincipalReference(lab_identity["actor"], PrincipalType.HUMAN_USER)
        self.operator_principal = PrincipalReference(
            lab_identity["operator"], PrincipalType.HUMAN_USER,
        )

    def _track(self, **ids):
        for key, values in ids.items():
            getattr(self, key).update(values)
        self.ledger.add(**ids)

    def cleanup(self):
        if not any((self.approvals, self.intents, self.orgs, self.principals)):
            return
        values = {
            "approvals": set(self.approvals), "intents": set(self.intents),
            "orgs": set(self.orgs), "principals": set(self.principals),
        }
        e = engine()
        try:
            with e.begin() as c:
                verify_db(c)
                delete_fixture_rows(c, **values)
                verify_fixture_rows_absent(c, **values)
        finally:
            e.dispose()
        self.ledger.remove(**values)
        self.approvals, self.intents, self.orgs, self.principals = set(), set(), set(), set()

    def executor(self):
        verifier_type = __import__(
            "eaag_persistence.fp005_target", fromlist=["FP005TargetVerifier"]
        ).FP005TargetVerifier
        expected = os.environ.get("EAAG_EXPECTED_LEDGER")
        verifier = (
            verifier_type(CONFIG["port"], expected_revision=expected)
            if expected in {"fp005_007", "fp005_008"}
            else verifier_type(CONFIG["port"])
        )
        return FP005ManagementExecutor(
            lambda: self.management.connect().execution_options(
                isolation_level="SERIALIZABLE",
            ),
            verifier=verifier,
        )

    def subject_principal(self):
        principal = unique("subject")
        self._track(principals=[principal])
        e = engine()
        try:
            with e.begin() as c:
                verify_db(c)
                c.execute(text(
                    "INSERT INTO identity.principals VALUES "
                    "(:id,'human-user','Synthetic CAP subject','active',1)"
                ), {"id": principal})
                c.execute(text(
                    "INSERT INTO identity.credentials VALUES "
                    "(:id,'$argon2id$v=19$m=1,t=1,p=1$c2FsdA$c2FsdA',1,false)"
                ), {"id": principal})
        finally:
            e.dispose()
        return PrincipalReference(principal, PrincipalType.HUMAN_USER)

    def inactive_principal(self):
        principal = unique("disabled")
        self._track(principals=[principal])
        e = engine()
        try:
            with e.begin() as c:
                verify_db(c)
                c.execute(text(
                    "INSERT INTO identity.principals VALUES "
                    "(:id,'human-user','Synthetic disabled','disabled',1)"
                ), {"id": principal})
        finally:
            e.dispose()
        return PrincipalReference(principal, PrincipalType.HUMAN_USER)

    def issue(self, binding):
        self._track(approvals=[binding.approval_id], intents=[binding.intent_id])
        with self.operator.connect().execution_options(
            isolation_level="SERIALIZABLE",
        ) as c:
            result = FP005ApprovalIssuer(c).issue(binding)
            c.commit()
        return result

    def issue_raw(self, **params):
        self._track(approvals=[params["approval"]], intents=[params["intent"]])
        with self.operator.connect().execution_options(
            isolation_level="SERIALIZABLE",
        ) as c:
            result = c.execute(ISSUE_SQL, params).scalar_one()
            c.commit()
        return result

    def make_binding(self, *, operation, scope, payload, approval=None, intent=None,
                     actor=None, operator=None, subject=None, policy=POLICY,
                     session=None, issued_at=None, expires_at=None, correlation=None):
        now = issued_at or datetime.now(UTC)
        return ManagementApprovalBinding(
            approval or unique("approval"), intent or unique("intent"),
            actor or self.actor, operator or self.operator_principal,
            subject or self.actor, operation, scope, policy,
            correlation or unique("corr"), payload, session or self.identity["session"],
            now, expires_at or now + timedelta(minutes=10),
        )

    def audit_event(self, event_id, action, now, resource_id, kind, revision, request,
                    correlation):
        event = AuditEvent(
            event_id,
            EventType.ORGANIZATION_CHANGE if action.startswith("organization.")
            else EventType.WORKSPACE_CHANGE,
            now, Scope("platform"), action, Outcome.SUCCEEDED, "controlled-management",
            request, correlation, "internal", ActorResolution.AUTHENTICATED,
            principal=self.actor,
            resource=AuditResource(resource_id, kind, revision) if resource_id else None,
        )
        return compute_digest(event)

    def create_org(self, name="Controlled Organization"):
        suffix = uuid4().hex[:10]
        org = f"{PREFIX}-org-{suffix}"
        self._track(orgs=[org])
        workspace = f"{PREFIX}-ws-{suffix}"
        role_org = f"{PREFIX}-rorg-{suffix}"
        role_ws = f"{PREFIX}-rws-{suffix}"
        assignment_org = f"{PREFIX}-aorg-{suffix}"
        assignment_ws = f"{PREFIX}-aws-{suffix}"
        request = unique("req")
        correlation = unique("corr")
        event_create, event_ws, event_admin = (
            unique("evt-org"), unique("evt-ws"), unique("evt-admin"),
        )
        now = datetime.now(UTC)
        payload = organization_payload(
            "organization.create", None, None, POLICY, org, workspace, name, "UTC", "en",
            None, None, role_org, role_ws, assignment_org, assignment_ws, request,
            event_create, event_ws, event_admin,
        )
        binding = self.make_binding(
            operation="organization.create", scope=Scope("platform"), payload=payload,
            correlation=correlation,
        )
        digests = (
            self.audit_event(event_create, "organization.create", now, org,
                             "organization", "v1", request, correlation),
            self.audit_event(event_ws, "workspace.create", now, workspace,
                             "workspace", "v1", request, correlation),
            self.audit_event(event_admin, "organization.initial-administration", now,
                             self.identity["actor"], "principal", None, request, correlation),
        )
        self.issue(binding)
        outcome = self.executor().run(lambda adapter: adapter.execute_organization_create(
            binding, org_id=org, workspace_id=workspace, name=name, timezone="UTC",
            locale="en", retention=None, locality=None, role_org=role_org,
            role_ws=role_ws, assignment_org=assignment_org, assignment_ws=assignment_ws,
            now=now, request_id=request, event_create=event_create,
            event_workspace=event_ws, event_admin=event_admin,
            digest_create=digests[0], digest_workspace=digests[1], digest_admin=digests[2],
        ))
        if not outcome.succeeded:
            raise AssertionError(f"organization create failed: {outcome.diagnostic}")
        return {
            "org": org, "workspace": workspace, "role_org": role_org, "role_ws": role_ws,
            "assignment_org": assignment_org, "assignment_ws": assignment_ws,
            "name": name, "request": request, "correlation": correlation,
            "events": (event_create, event_ws, event_admin), "event_digests": digests,
            "now": now, "binding": binding,
        }

    def create_workspace(self, case, name="Controlled Workspace"):
        workspace = unique("ws")
        request, correlation, event_id = unique("req"), unique("corr"), unique("evt")
        now = datetime.now(UTC)
        policy_refs = "[]"
        payload = workspace_create_payload(
            "workspace.create", case["org"], POLICY, workspace, name, "UTC",
            policy_refs, request, event_id,
        )
        binding = self.make_binding(
            operation="workspace.create",
            scope=Scope("organization", OrganizationId(case["org"])),
            payload=payload, correlation=correlation,
        )
        self.issue(binding)
        digest = self.audit_event(
            event_id, "workspace.create", now, workspace, "workspace", "v1",
            request, correlation,
        )
        outcome = self.executor().run(lambda adapter: adapter.execute_workspace_create(
            binding, workspace_id=workspace, name=name, timezone="UTC",
            policy_refs=policy_refs, now=now, request_id=request, event_id=event_id,
            event_digest=digest,
        ))
        if not outcome.succeeded:
            raise AssertionError(f"workspace create failed: {outcome.diagnostic}")
        return {
            "workspace": workspace, "name": name, "policy_refs": policy_refs,
            "timezone": "UTC", "request": request, "correlation": correlation,
            "event": event_id, "digest": digest, "now": now, "binding": binding,
        }

    def update_workspace_binding(self, case, workspace_case, operation, new_name,
                                 expected, timezone="UTC", policy_refs="[]"):
        request, event_id = unique("req"), unique("evt")
        correlation = unique("corr")
        now = datetime.now(UTC)
        payload = workspace_update_payload(
            operation, case["org"], POLICY, workspace_case["workspace"], expected,
            new_name, timezone, policy_refs, request, event_id,
        )
        binding = self.make_binding(
            operation=operation,
            scope=Scope(
                "workspace", OrganizationId(case["org"]),
                __import__("eaag_domain.values", fromlist=["WorkspaceId"]).WorkspaceId(
                    workspace_case["workspace"],
                ),
            ),
            payload=payload, correlation=correlation,
        )
        digest = self.audit_event(
            event_id, operation, now, workspace_case["workspace"], "workspace",
            f"v{expected + 1}", request, correlation,
        )
        return binding, request, event_id, digest, now

    def execute_workspace_update(self, binding, workspace_case, request, event_id,
                                 digest, now, *, expected, name, timezone="UTC",
                                 policy_refs="[]"):
        return self.executor().run(lambda adapter: adapter.execute_workspace_update(
            binding, expected=expected, now=now, name=name, timezone=timezone,
            policy_refs=policy_refs, request_id=request, event_id=event_id,
            event_digest=digest,
        ))

    def update_org_binding(self, case, operation, new_name, expected=1):
        request, event_id = unique("req"), unique("evt")
        correlation = unique("corr")
        now = datetime.now(UTC)
        payload = organization_update_payload(
            operation, case["org"], POLICY, expected, new_name, "UTC", "en", None, None,
            request, event_id,
        )
        binding = self.make_binding(
            operation=operation, scope=Scope("organization", OrganizationId(case["org"])),
            payload=payload, correlation=correlation,
        )
        digest = self.audit_event(
            event_id, operation, now, case["org"], "organization", f"v{expected + 1}",
            request, correlation,
        )
        return binding, request, event_id, digest, now

    def execute_org_update(self, binding, request, event_id, digest, now, *, expected=1,
                           name=None, timezone="UTC", locale="en", retention=None,
                           locality=None):
        return self.executor().run(lambda adapter: adapter.execute_organization_update(
            binding, expected=expected, now=now, name=name, timezone=timezone,
            locale=locale, retention=retention, locality=locality, request_id=request,
            event_id=event_id, event_digest=digest,
        ))


@pytest.fixture
def case(lab_identity, management_engine, operator_engine):
    value = CapabilityCase(lab_identity, management_engine, operator_engine)
    try:
        yield value
    finally:
        value.cleanup()


def test_CAP_00_constraint_catalog_and_live_cleanup_contract(case):
    e = engine()
    try:
        with e.connect() as c:
            verify_db(c)
            catalog = verify_constraint_contract(c)
            assert sorted(
                (row["table_schema"], row["constraint_name"], row["deferrable"],
                 row["initially_deferred"])
                for row in catalog
            ) == [
                ("governance", "fp005_approval_intent_fk", True, True),
                ("governance", "fp005_intent_approval_fk", True, True),
            ]
            c.rollback()
        with e.begin() as c:
            verify_db(c)
            c.exec_driver_sql(SET_CONSTRAINTS_SQL)
    finally:
        e.dispose()
    binding = case.make_binding(
        operation="organization.create", scope=Scope("platform"), payload="0" * 64,
    )
    case.issue(binding)
    e = engine()
    try:
        with e.connect() as c:
            verify_db(c)
            assert c.execute(text(
                "SELECT count(*) FROM governance.fp005_management_approvals "
                "WHERE approval_id=:id"
            ), {"id": binding.approval_id}).scalar_one() == 1
            assert c.execute(text(
                "SELECT count(*) FROM governance.fp005_management_intents "
                "WHERE intent_id=:id"
            ), {"id": binding.intent_id}).scalar_one() == 1
    finally:
        e.dispose()
    case.cleanup()
    e = engine()
    try:
        with e.connect() as c:
            verify_db(c)
            assert c.execute(text(
                "SELECT count(*) FROM governance.fp005_management_approvals "
                "WHERE approval_id=:id"
            ), {"id": binding.approval_id}).scalar_one() == 0
            assert c.execute(text(
                "SELECT count(*) FROM governance.fp005_management_intents "
                "WHERE intent_id=:id"
            ), {"id": binding.intent_id}).scalar_one() == 0
    finally:
        e.dispose()
    case.cleanup()


def test_CAP_00_live_manifest_recovery_is_transactional(case, tmp_path):
    binding = case.make_binding(
        operation="organization.create", scope=Scope("platform"), payload="0" * 64,
    )
    case.issue(binding)
    manifest = tmp_path / MANIFEST_FILENAME
    manifest.write_text(json.dumps(manifest_payload(
        cluster_id=case.identity["clusterId"], database=CONFIG["database"],
        marker=CONFIG["marker"], approvals=[binding.approval_id],
        intents=[binding.intent_id],
    )), encoding="utf-8")
    e = engine()
    try:
        with e.connect() as c:
            verify_db(c)
        summary = recover_fixture_manifest(
            e, manifest, cluster_id=case.identity["clusterId"],
            database=CONFIG["database"], marker=CONFIG["marker"],
        )
        assert summary["manifestRemoved"] is True
        assert summary["rowsAbsentAfter"] is True
        assert not manifest.exists()
        with e.connect() as c:
            verify_db(c)
            assert c.execute(text(
                "SELECT count(*) FROM governance.fp005_management_approvals "
                "WHERE approval_id=:id"
            ), {"id": binding.approval_id}).scalar_one() == 0
            assert c.execute(text(
                "SELECT count(*) FROM governance.fp005_management_intents "
                "WHERE intent_id=:id"
            ), {"id": binding.intent_id}).scalar_one() == 0
    finally:
        e.dispose()


def test_CAP_01_02_03_management_profile_and_envelope(management_engine, identity_engine):
    from eaag_persistence.fp005_target import FP005TargetVerifier

    verifier = FP005TargetVerifier(CONFIG["port"])
    with management_engine.connect() as c:
        verifier.verify_management_profile(c)
        assert tuple(c.execute(text(
            "SELECT current_user,current_setting('transaction_isolation')"
        )).one()) == ("eaag_fp005_management", "read committed")
    with management_engine.connect().execution_options(
        isolation_level="SERIALIZABLE",
    ) as c:
        assert c.execute(text("SHOW transaction_isolation")).scalar_one() == "serializable"
    with identity_engine.connect() as c:
        assert c.execute(text(
            "SELECT organization.fp005_management_allowed()"
        )).scalar_one() is True
        roles = c.execute(text(
            "SELECT rolsuper,rolbypassrls,rolinherit,rolcanlogin FROM pg_roles "
            "WHERE rolname IN ('eaag_fp005_execution_owner','eaag_fp005_approval_owner') "
            "ORDER BY rolname"
        )).all()
        assert [tuple(row) for row in roles] == [
            (False, False, False, False), (False, False, False, False),
        ]
    with identity_engine.connect() as c:
        assert tuple(c.execute(text(
            "SELECT rolsuper,rolbypassrls,rolinherit,rolcanlogin FROM pg_roles "
            "WHERE rolname='eaag_fp005_management'"
        )).one()) == (False, False, False, True)


def test_CAP_02_role_properties_and_no_direct_access(management_engine, operator_engine):
    for engine_value, role in (
        (management_engine, "eaag_fp005_management"),
        (operator_engine, "eaag_fp005_operator"),
    ):
        with engine_value.connect() as c:
            assert tuple(c.execute(text(
                "SELECT NOT rolsuper AND NOT rolbypassrls AND NOT rolinherit "
                "AND NOT EXISTS(SELECT 1 FROM pg_auth_members m WHERE m.member=r.oid) "
                "FROM pg_roles r WHERE rolname=:role"
            ), {"role": role}).one()) == (True,)
            assert c.execute(text(
                "SELECT count(*) FROM pg_proc p WHERE p.pronamespace="
                "'governance'::regnamespace AND p.proname IN ("
                "'fp005_issue_management_approval','fp005_consume_management_approval') "
                "AND has_function_privilege(current_user,p.oid,'EXECUTE')"
            )).scalar_one() == 0
    ledger_probe = (
        "WITH ns AS (SELECT oid FROM pg_namespace WHERE nspname='s02_migrations'), "
        "rel AS (SELECT c.oid FROM pg_class c JOIN ns ON ns.oid=c.relnamespace "
        "WHERE c.relname='alembic_version') "
        "SELECT "
        "EXISTS(SELECT 1 FROM ns WHERE has_schema_privilege(current_user,ns.oid,'USAGE')), "
        "EXISTS(SELECT 1 FROM rel WHERE has_table_privilege(current_user,rel.oid,'SELECT')), "
        "EXISTS(SELECT 1 FROM rel WHERE has_table_privilege(current_user,rel.oid,'INSERT')), "
        "EXISTS(SELECT 1 FROM rel WHERE has_table_privilege(current_user,rel.oid,'UPDATE')), "
        "EXISTS(SELECT 1 FROM rel WHERE has_table_privilege(current_user,rel.oid,'DELETE'))"
    )
    with management_engine.connect() as c:
        assert tuple(c.execute(text(ledger_probe)).one()) == (
            True, True, False, False, False,
        )
        assert c.execute(text(
            "SELECT version_num FROM s02_migrations.alembic_version"
        )).scalars().all() == ["fp005_008"]
        assert c.execute(text(
            "SELECT count(*) FROM pg_proc p WHERE p.pronamespace="
            "'governance'::regnamespace AND p.proname IN ("
            "'fp005_execute_organization_create','fp005_execute_organization_update',"
            "'fp005_execute_workspace_create','fp005_execute_workspace_update') "
            "AND has_function_privilege(current_user,p.oid,'EXECUTE')"
        )).scalar_one() == 4
        c.rollback()
    with operator_engine.connect() as c:
        assert c.execute(text(
            "SELECT has_function_privilege(current_user,"
            "'governance.fp005_execute_organization_create("
            "text,text,text,text,text,text,text,text,text,text,text,text,text,text,"
            "text,text,text,text,text,text,text,timestamptz,text,text,text,text,text,"
            "text,text)','EXECUTE')"
        )).scalar_one() is False
        assert tuple(c.execute(text(ledger_probe)).one()) == (
            False, False, False, False, False,
        )
        c.rollback()
        with pytest.raises(DBAPIError) as caught:
            c.execute(text("SELECT version_num FROM s02_migrations.alembic_version"))
        assert caught.value.orig.sqlstate == "42501"
        c.rollback()


def test_CAP_03_effective_privilege_envelope():
    from eaag_persistence.fp005_target import FP005TargetVerifier

    e = engine()
    try:
        with e.connect() as c:
            verify_db(c)
            assert c.execute(text(
                "SELECT count(*) FROM pg_proc p JOIN pg_roles r ON r.oid=p.proowner "
                "WHERE p.pronamespace='governance'::regnamespace AND p.proname IN ("
                "'fp005_execute_organization_create','fp005_execute_organization_update',"
                "'fp005_execute_workspace_create','fp005_execute_workspace_update') "
                "AND p.prosecdef AND r.rolname='eaag_fp005_execution_owner' "
                "AND p.proconfig @> ARRAY['search_path=pg_catalog']"
            )).scalar_one() == 4
            assert FP005TargetVerifier(CONFIG["port"]).port == CONFIG["port"]
    finally:
        e.dispose()


def test_CAP_04_05_operator_management_separation(case, operator_engine, management_engine):
    now = datetime.now(UTC)
    payload = organization_payload(
        "organization.create", None, None, POLICY, unique("org"), unique("ws"),
        "Name", "UTC", "en", None, None, unique("r1"), unique("r2"),
        unique("a1"), unique("a2"), unique("req"), unique("e1"), unique("e2"), unique("e3"),
    )
    binding = case.make_binding(
        operation="organization.create", scope=Scope("platform"), payload=payload,
    )
    with management_engine.connect().execution_options(
        isolation_level="SERIALIZABLE",
    ) as c:
        with pytest.raises(DBAPIError) as caught:
            c.execute(ISSUE_SQL, {
                "approval": binding.approval_id, "intent": binding.intent_id,
                "actor": binding.actor.principal_id, "actor_type": "human-user",
                "operator": binding.operator.principal_id, "subject": binding.subject.principal_id,
                "operation": binding.operation, "org": None, "ws": None,
                "policy": POLICY, "correlation": binding.correlation_ref,
                "payload_digest": payload, "session": binding.session_digest,
                "issued": now, "expires": now + timedelta(minutes=5),
            })
        assert caught.value.orig.sqlstate == "42501"
        c.rollback()
    with operator_engine.connect().execution_options(
        isolation_level="SERIALIZABLE",
    ) as c:
        with pytest.raises(DBAPIError) as caught:
            c.execute(text(
                "SELECT governance.fp005_execute_organization_create("
                ":a,:i,:s,:ac,:at,:su,:op,:o,:w,:p,:oi,:wi,:n,:tz,:l,:r,:lo,"
                ":ro,:rw,:ao,:aw,:now,:req,:e1,:e2,:e3,:d1,:d2,:d3)"
            ), {
                "a": "fp005cap-x1", "i": "fp005cap-x2", "s": ACTOR_SESSION,
                "ac": ACTOR_ID, "at": "human-user", "su": ACTOR_ID,
                "op": "organization.create", "o": None, "w": None, "p": POLICY,
                "oi": "fp005cap-xorg", "wi": "fp005cap-xws", "n": "N", "tz": "UTC",
                "l": "en", "r": None, "lo": None, "ro": "fp005cap-ror",
                "rw": "fp005cap-rws", "ao": "fp005cap-aor", "aw": "fp005cap-aws",
                "now": now, "req": "fp005cap-req", "e1": "fp005cap-e1",
                "e2": "fp005cap-e2", "e3": "fp005cap-e3", "d1": "0" * 64,
                "d2": "0" * 64, "d3": "0" * 64,
            })
        assert caught.value.orig.sqlstate == "42501"
        c.rollback()
    for sql in (
        "SELECT governance.fp005_consume_management_approval("
        "'a','b','c','d',NULL,NULL,'e')",
        "SELECT governance.fp005_begin_management_execution("
        "'a','b','" + "0" * 64 + "','c','human-user','d','organization.create',"
        "NULL,NULL,'p','" + "0" * 64 + "')",
        "SELECT audit.fp005_append_management("
        "'e','organization-change',now(),'a','human-user','organization.create',"
        "'succeeded','r','q','c','authenticated',NULL,NULL,NULL,NULL,'" + "0" * 64 + "')",
    ):
        with management_engine.connect().execution_options(
            isolation_level="SERIALIZABLE",
        ) as c:
            with pytest.raises(DBAPIError) as caught:
                c.execute(text(sql))
            assert caught.value.orig.sqlstate == "42501"
            c.rollback()


def test_CAP_05_standalone_bypass_denied(case, management_engine):
    # Even with a genuine issued approval, standalone consume is not granted.
    payload = "0" * 64
    binding = case.make_binding(
        operation="organization.create", scope=Scope("platform"), payload=payload,
    )
    # Issue is valid except payload is opaque here; no execution attempted.
    case.issue(binding)
    with management_engine.connect().execution_options(
        isolation_level="SERIALIZABLE",
    ) as c:
        with pytest.raises(DBAPIError) as caught:
            c.execute(text(
                "SELECT governance.fp005_consume_management_approval("
                ":a,:actor,:subject,:op,NULL,NULL,:p)"
            ), {
                "a": binding.approval_id, "actor": ACTOR_ID, "subject": ACTOR_ID,
                "op": "organization.create", "p": POLICY,
            })
        assert caught.value.orig.sqlstate == "42501"
        c.rollback()


def test_CAP_06_issuance_requires_genuine_authority(case, operator_engine):
    now = datetime.now(UTC)
    base = {
        "approval": unique("approval"), "intent": unique("intent"),
        "actor": ACTOR_ID, "actor_type": "human-user", "operator": OPERATOR_ID,
        "subject": ACTOR_ID, "operation": "organization.create", "org": None, "ws": None,
        "policy": POLICY, "correlation": unique("corr"), "payload_digest": "0" * 64,
        "session": ACTOR_SESSION, "issued": now, "expires": now + timedelta(minutes=5),
    }
    with operator_engine.connect().execution_options(
        isolation_level="SERIALIZABLE",
    ) as c:
        wrong_session = dict(base, session="d" * 64)
        with pytest.raises(DBAPIError) as caught:
            c.execute(ISSUE_SQL, wrong_session)
        assert caught.value.orig.sqlstate in {"42501", "23514"}
        c.rollback()
    inactive = case.inactive_principal().principal_id
    with operator_engine.connect().execution_options(
        isolation_level="SERIALIZABLE",
    ) as c:
        with pytest.raises(DBAPIError) as caught:
            c.execute(ISSUE_SQL, dict(base, subject=inactive))
        assert caught.value.orig.sqlstate == "23514"
        c.rollback()
    org = unique("org")
    with operator_engine.connect().execution_options(
        isolation_level="SERIALIZABLE",
    ) as c:
        with pytest.raises(DBAPIError) as caught:
            c.execute(ISSUE_SQL, dict(
                base, operation="workspace.create", org=org, ws=None,
            ))
        assert caught.value.orig.sqlstate == "42501"
        c.rollback()


def test_CAP_07_atomic_execution_and_replay_rejection(case):
    created = case.create_org()
    e = engine()
    try:
        with e.connect() as c:
            verify_db(c)
            assert c.execute(text(
                "SELECT consumed FROM governance.fp005_management_approvals "
                "WHERE approval_id=:id"
            ), {"id": created["binding"].approval_id}).scalar_one() is True
            assert c.execute(text(
                "SELECT count(*) FROM governance.fp005_management_intents "
                "WHERE intent_id=:id AND consumed"
            ), {"id": created["binding"].intent_id}).scalar_one() == 1
            assert c.execute(text(
                "SELECT count(*) FROM audit.events WHERE audit_event_id = ANY(:ids)"
            ), {"ids": list(created["events"])}).scalar_one() == 3
            assert c.execute(text(
                "SELECT count(*) FROM audit.outbox WHERE audit_event_id = ANY(:ids)"
            ), {"ids": list(created["events"])}).scalar_one() == 3
            assert tuple(c.execute(text(
                "SELECT name,version FROM organization.organizations "
                "WHERE organization_id=:id"
            ), {"id": created["org"]}).one()) == ("Controlled Organization", 1)
    finally:
        e.dispose()
    replay = case.executor().run(lambda adapter: adapter.execute_organization_create(
        created["binding"], org_id=created["org"], workspace_id=created["workspace"],
        name=created["name"], timezone="UTC", locale="en", retention=None, locality=None,
        role_org=created["role_org"], role_ws=created["role_ws"],
        assignment_org=created["assignment_org"], assignment_ws=created["assignment_ws"],
        now=created["now"], request_id=created["request"],
        event_create=created["events"][0], event_workspace=created["events"][1],
        event_admin=created["events"][2], digest_create=created["event_digests"][0],
        digest_workspace=created["event_digests"][1], digest_admin=created["event_digests"][2],
    ))
    assert not replay.succeeded
    assert replay.diagnostic == "sqlstate=23514:invalid"


def test_CAP_08_substitution_rejected(case, management_engine):
    created = case.create_org()
    binding, request, event_id, digest, now = case.update_org_binding(
        created, "organization.update", "Renamed Organization",
    )
    case.issue(binding)
    other = case.subject_principal()
    bad_actor = case.make_binding(
        operation="organization.update",
        scope=Scope("organization", OrganizationId(created["org"])),
        payload=binding.payload_digest, approval=binding.approval_id,
        intent=binding.intent_id, actor=other, subject=binding.subject,
        correlation=binding.correlation_ref,
    )
    outcome = case.execute_org_update(
        bad_actor, request, event_id, digest, now, name="Renamed Organization",
    )
    assert outcome.diagnostic == "sqlstate=23514:invalid"
    bad_subject = case.make_binding(
        operation="organization.update",
        scope=Scope("organization", OrganizationId(created["org"])),
        payload=binding.payload_digest, approval=binding.approval_id,
        intent=binding.intent_id, actor=binding.actor, subject=other,
        correlation=binding.correlation_ref,
    )
    outcome = case.execute_org_update(
        bad_subject, request, event_id, digest, now, name="Renamed Organization",
    )
    assert outcome.diagnostic == "sqlstate=23514:invalid"
    bad_scope = case.make_binding(
        operation="organization.update",
        scope=Scope("organization", OrganizationId(unique("org"))),
        payload=binding.payload_digest, approval=binding.approval_id,
        intent=binding.intent_id, correlation=binding.correlation_ref,
    )
    outcome = case.execute_org_update(
        bad_scope, request, event_id, digest, now, name="Renamed Organization",
    )
    assert outcome.diagnostic == "sqlstate=23514:invalid"
    outcome = case.execute_org_update(
        binding, request, event_id, digest, now, name="Payload Substitution",
    )
    assert outcome.diagnostic == "sqlstate=23514:invalid"
    with management_engine.connect().execution_options(
        isolation_level="SERIALIZABLE",
    ) as c:
        with pytest.raises(DBAPIError) as caught:
            c.execute(text(
                "SELECT governance.fp005_execute_organization_create("
                ":a,:i,:s,:ac,:at,:su,:op,:o,:w,:p,:oi,:wi,:n,:tz,:l,:r,:lo,"
                ":ro,:rw,:ao,:aw,:now,:req,:e1,:e2,:e3,:d1,:d2,:d3)"
            ), {
                "a": binding.approval_id, "i": binding.intent_id,
                "s": binding.session_digest, "ac": ACTOR_ID, "at": "human-user",
                "su": ACTOR_ID, "op": "organization.create", "o": None, "w": None,
                "p": POLICY, "oi": unique("org"), "wi": unique("ws"), "n": "N",
                "tz": "UTC", "l": "en", "r": None, "lo": None,
                "ro": unique("ro"), "rw": unique("rw"), "ao": unique("ao"),
                "aw": unique("aw"), "now": now, "req": request,
                "e1": unique("e"), "e2": unique("e"), "e3": unique("e"),
                "d1": digest, "d2": digest, "d3": digest,
            })
        assert caught.value.orig.sqlstate == "23514"
        c.rollback()
    # The original approval remained unconsumed and the original mutation is still available.
    success = case.execute_org_update(
        binding, request, event_id, digest, now, name="Renamed Organization",
    )
    assert success.succeeded


def test_CAP_09_wrong_isolation_rejected(case, operator_engine, management_engine):
    created = case.create_org()
    payload = "0" * 64
    binding = case.make_binding(
        operation="organization.update", scope=Scope(
            "organization", OrganizationId(created["org"]),
        ), payload=payload,
    )
    with operator_engine.connect() as c:  # READ COMMITTED default
        with pytest.raises(DBAPIError) as caught:
            FP005ApprovalIssuer(c).issue(binding)
        assert caught.value.orig.sqlstate == "42501"
        c.rollback()
    valid, request, event_id, digest, now = case.update_org_binding(
        created, "organization.update", "Wrong Isolation Name",
    )
    case.issue(valid)
    with management_engine.connect() as c:  # READ COMMITTED
        with pytest.raises(DBAPIError) as caught:
            c.execute(text(
                "SELECT governance.fp005_execute_organization_update("
                ":a,:i,:s,:ac,:at,:su,:op,:o,:w,:p,:ex,:now,:n,:tz,:l,:r,:lo,"
                ":req,:ev,:dg)"
            ), {
                "a": valid.approval_id, "i": valid.intent_id,
                "s": valid.session_digest, "ac": valid.actor.principal_id,
                "at": "human-user", "su": valid.subject.principal_id,
                "op": valid.operation, "o": created["org"], "w": None,
                "p": POLICY, "ex": 1, "now": now, "n": "Wrong Isolation Name",
                "tz": "UTC", "l": "en", "r": None, "lo": None, "req": request,
                "ev": event_id, "dg": digest,
            })
        assert caught.value.orig.sqlstate == "42501"
        c.rollback()


def test_CAP_10_direct_protected_access_denied(management_engine, operator_engine,
                                               identity_engine):
    tables = (
        "governance.fp005_management_approvals",
        "governance.fp005_management_intents",
        "organization.organizations",
        "audit.events",
        "audit.outbox",
    )
    for engine_value in (management_engine, operator_engine, identity_engine):
        for table in tables:
            with engine_value.connect() as c:
                with pytest.raises(DBAPIError) as caught:
                    c.execute(text(f"SELECT * FROM {table} LIMIT 1"))
                assert caught.value.orig.sqlstate == "42501"
                c.rollback()


def test_CAP_11_scope_boundary_and_payload_binding(case):
    first = case.create_org("First Organization")
    second = case.create_org("Second Organization")
    binding, request, event_id, digest, now = case.update_org_binding(
        second, "organization.update", "Second Renamed",
    )
    case.issue(binding)
    swapped = case.make_binding(
        operation="organization.update",
        scope=Scope("organization", OrganizationId(first["org"])),
        payload=binding.payload_digest, approval=binding.approval_id,
        intent=binding.intent_id, correlation=binding.correlation_ref,
    )
    outcome = case.execute_org_update(
        swapped, request, event_id, digest, now, name="Second Renamed",
    )
    assert outcome.diagnostic == "sqlstate=23514:invalid"
    success = case.execute_org_update(
        binding, request, event_id, digest, now, name="Second Renamed",
    )
    assert success.succeeded


def test_CAP_12_expired_revoked_replay_rejected(case):
    created = case.create_org()
    binding, request, event_id, digest, now = case.update_org_binding(
        created, "organization.update", "Expired Name",
    )
    case.issue(binding)
    e = engine()
    try:
        with e.begin() as c:
            verify_db(c)
            c.execute(text(
                "UPDATE governance.fp005_management_approvals SET issued_at=now()"
                "-interval '2 minutes',expires_at=now()-interval '1 minute' "
                "WHERE approval_id=:id"
            ), {"id": binding.approval_id})
            c.execute(text(
                "UPDATE governance.fp005_management_intents SET issued_at=now()"
                "-interval '2 minutes',expires_at=now()-interval '1 minute' "
                "WHERE intent_id=:id"
            ), {"id": binding.intent_id})
    finally:
        e.dispose()
    outcome = case.execute_org_update(
        binding, request, event_id, digest, now, name="Expired Name",
    )
    assert outcome.diagnostic == "sqlstate=23514:invalid"
    binding2, request2, event2, digest2, now2 = case.update_org_binding(
        created, "organization.update", "Revoked Name",
    )
    case.issue(binding2)
    e = engine()
    try:
        with e.begin() as c:
            verify_db(c)
            c.execute(text(
                "UPDATE governance.fp005_management_approvals SET revoked=true "
                "WHERE approval_id=:id"
            ), {"id": binding2.approval_id})
            c.execute(text(
                "UPDATE governance.fp005_management_intents SET revoked=true "
                "WHERE intent_id=:id"
            ), {"id": binding2.intent_id})
    finally:
        e.dispose()
    outcome = case.execute_org_update(
        binding2, request2, event2, digest2, now2, name="Revoked Name",
    )
    assert outcome.diagnostic == "sqlstate=23514:invalid"


def test_CAP_13_coordinated_guard_and_lifecycle_preserved(case):
    created = case.create_org()
    e = engine()
    try:
        with e.connect() as c:
            verify_db(c)
            assert c.execute(text(
                "SELECT count(*) FROM pg_trigger WHERE tgname='coordinated_writer' "
                "AND tgrelid IN ('organization.organization_memberships'::regclass,"
                "'organization.workspace_memberships'::regclass,"
                "'governance.roles'::regclass,'governance.assignments'::regclass)"
            )).scalar_one() == 4
            assert c.execute(text(
                "SELECT pg_get_functiondef("
                "'governance.coordinated_writer_guard()'::regprocedure)"
            )).scalar_one().find("eaag_fp005_management") >= 0
    finally:
        e.dispose()
    suspend_binding, req1, evt1, dig1, now1 = case.update_org_binding(
        created, "organization.suspend", created["name"], expected=1,
    )
    case.issue(suspend_binding)
    suspended = case.execute_org_update(
        suspend_binding, req1, evt1, dig1, now1, name=created["name"], expected=1,
    )
    assert suspended.succeeded
    reactivate, req2, evt2, dig2, now2 = case.update_org_binding(
        created, "organization.reactivate", created["name"], expected=2,
    )
    case.issue(reactivate)
    active = case.execute_org_update(
        reactivate, req2, evt2, dig2, now2, name=created["name"], expected=2,
    )
    assert active.succeeded
    invalid, req3, evt3, dig3, now3 = case.update_org_binding(
        created, "organization.reactivate", created["name"], expected=3,
    )
    case.issue(invalid)
    denied = case.execute_org_update(
        invalid, req3, evt3, dig3, now3, name=created["name"], expected=3,
    )
    assert denied.diagnostic == "sqlstate=23514:invalid"
    e = engine()
    try:
        with e.connect() as c:
            verify_db(c)
            assert tuple(c.execute(text(
                "SELECT status,version FROM organization.organizations "
                "WHERE organization_id=:id"
            ), {"id": created["org"]}).one()) == ("active", 3)
    finally:
        e.dispose()


def test_CAP_14_canonical_audit_interoperability(case, identity_engine):
    created = case.create_org()
    e = engine()
    try:
        with e.connect() as c:
            verify_db(c)
            stored = c.execute(text(
                "SELECT audit_event_id,event_type,outcome,principal_id,resource_id,"
                "resource_kind,resource_revision,integrity_digest,previous_digest,sequence "
                "FROM audit.events WHERE audit_event_id = ANY(:ids) ORDER BY sequence"
            ), {"ids": list(created["events"])}).all()
            assert len(stored) == 3
            assert [row[0] for row in stored] == list(created["events"])
            assert [row[7] for row in stored] == list(created["event_digests"])
            assert all(row[2] == "succeeded" and row[3] == ACTOR_ID for row in stored)
            assert stored[1][8] == stored[0][7]
            assert stored[2][8] == stored[1][7]
            assert c.execute(text(
                "SELECT count(*) FROM audit.outbox WHERE audit_event_id = ANY(:ids) "
                "AND delivery_state='pending' AND attempts=0"
            ), {"ids": list(created["events"])}).scalar_one() == 3
    finally:
        e.dispose()
    with identity_engine.connect() as c:
        bound = c.execute(text(
            "SELECT upper_sequence,upper_digest FROM audit.fp005_platform_history_bound()"
        )).mappings().one()
        upper, after = int(bound["upper_sequence"]), 0
        records = []
        while after < upper:
            page = c.execute(text(
                "SELECT * FROM audit.fp005_platform_history_page(:after,64,:upper)"
            ), {"after": after, "upper": upper}).mappings().all()
            if not page:
                break
            records.extend(reconstruct_platform_history(
                page, previous_digest=(
                    records[-1].integrity_digest if records else None
                ),
                after_sequence=(records[-1].sequence if records else 0),
            ))
            after = page[-1]["sequence"]
        assert {r.event.audit_event_id for r in records} >= set(created["events"])
        c.rollback()


def test_CAP_15_rollback_atomicity(case):
    created = case.create_org()
    binding, request, event_id, digest, now = case.update_org_binding(
        created, "organization.update", "Should Roll Back",
    )
    case.issue(binding)
    outcome = case.execute_org_update(
        binding, request, event_id, "not-a-sha256", now, name="Should Roll Back",
    )
    assert not outcome.succeeded
    assert outcome.diagnostic == "sqlstate=23514:invalid"
    e = engine()
    try:
        with e.connect() as c:
            verify_db(c)
            assert tuple(c.execute(text(
                "SELECT name,version FROM organization.organizations "
                "WHERE organization_id=:id"
            ), {"id": created["org"]}).one()) == (created["name"], 1)
            assert c.execute(text(
                "SELECT consumed FROM governance.fp005_management_approvals "
                "WHERE approval_id=:id"
            ), {"id": binding.approval_id}).scalar_one() is False
            assert c.execute(text(
                "SELECT consumed FROM governance.fp005_management_intents "
                "WHERE intent_id=:id"
            ), {"id": binding.intent_id}).scalar_one() is False
            assert c.execute(text(
                "SELECT count(*) FROM audit.events WHERE audit_event_id=:id"
            ), {"id": event_id}).scalar_one() == 0
    finally:
        e.dispose()


def test_CAP_16_serialization_and_revision_conflict(case):
    created = case.create_org()
    first, req1, evt1, dig1, now1 = case.update_org_binding(
        created, "organization.update", "Concurrent One",
    )
    second, req2, evt2, dig2, now2 = case.update_org_binding(
        created, "organization.update", "Concurrent Two",
    )
    case.issue(first)
    case.issue(second)
    barrier = Barrier(2)

    def run(binding, request, event_id, digest, now, name):
        barrier.wait(timeout=10)
        return case.execute_org_update(
            binding, request, event_id, digest, now, name=name, expected=1,
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = [
            pool.submit(run, first, req1, evt1, dig1, now1, "Concurrent One"),
            pool.submit(run, second, req2, evt2, dig2, now2, "Concurrent Two"),
        ]
        results = [future.result(timeout=30) for future in outcomes]
    assert sum(result.succeeded for result in results) == 1
    failures = [result for result in results if not result.succeeded]
    assert len(failures) == 1
    assert failures[0].diagnostic == "sqlstate=40001:serialization"
    e = engine()
    try:
        with e.connect() as c:
            verify_db(c)
            assert c.execute(text(
                "SELECT version FROM organization.organizations WHERE organization_id=:id"
            ), {"id": created["org"]}).scalar_one() == 2
    finally:
        e.dispose()


def test_CAP_18_live_rollback_leaves_clean_transaction(case):
    created = case.create_org()
    binding, request, event_id, digest, now = case.update_org_binding(
        created, "organization.update", "Rollback Clean",
    )
    case.issue(binding)
    outcome = case.execute_org_update(
        binding, request, event_id, "bad-digest", now, name="Rollback Clean",
    )
    assert not outcome.succeeded
    with case.management.connect() as c:
        assert c.execute(text("SELECT 1")).scalar_one() == 1
        assert c.execute(text("SHOW transaction_isolation")).scalar_one() == "read committed"
        c.rollback()
    assert case.management.pool.checkedout() == 0


def test_CAP_11b_workspace_create_update_atomic(case):
    created = case.create_org()
    new_workspace = case.create_workspace(created, "Workspace One")
    e = engine()
    try:
        with e.connect() as c:
            verify_db(c)
            assert c.execute(text(
                "SELECT count(*) FROM organization.workspace_memberships "
                "WHERE organization_id=:org AND workspace_id=:ws"
            ), {"org": created["org"], "ws": new_workspace["workspace"]}).scalar_one() == 0
            assert c.execute(text(
                "SELECT count(*) FROM governance.assignments "
                "WHERE organization_id=:org AND workspace_id=:ws"
            ), {"org": created["org"], "ws": new_workspace["workspace"]}).scalar_one() == 0
    finally:
        e.dispose()
    # A newly created workspace has no implicit actor membership or role grant
    # (FP005-D02: no organization-to-workspace authority inheritance).
    denied_binding, _, _, _, _ = case.update_workspace_binding(
        created, new_workspace, "workspace.update", "Workspace Renamed", 1,
        timezone="UTC", policy_refs="[]",
    )
    with pytest.raises(DBAPIError) as caught:
        case.issue(denied_binding)
    assert caught.value.orig.sqlstate == "42501"

    # Positive workspace lifecycle uses the SEC-01 Default Workspace, which has
    # explicit independent workspace membership/role assignment.
    default_workspace = {"workspace": created["workspace"]}
    binding, request, event_id, digest, now = case.update_workspace_binding(
        created, default_workspace, "workspace.update", "Workspace Renamed", 1,
        timezone=None, policy_refs="[]",
    )
    case.issue(binding)
    outcome = case.execute_workspace_update(
        binding, default_workspace, request, event_id, digest, now, expected=1,
        name="Workspace Renamed", timezone=None, policy_refs="[]",
    )
    assert outcome.succeeded
    suspend, req2, evt2, dig2, now2 = case.update_workspace_binding(
        created, default_workspace, "workspace.suspend", "Workspace Renamed", 2,
        timezone=None, policy_refs="[]",
    )
    case.issue(suspend)
    outcome = case.execute_workspace_update(
        suspend, default_workspace, req2, evt2, dig2, now2, expected=2,
        name="Workspace Renamed", timezone=None, policy_refs="[]",
    )
    assert outcome.succeeded
    reactivate, req3, evt3, dig3, now3 = case.update_workspace_binding(
        created, default_workspace, "workspace.reactivate", "Workspace Renamed", 3,
        timezone=None, policy_refs="[]",
    )
    case.issue(reactivate)
    outcome = case.execute_workspace_update(
        reactivate, default_workspace, req3, evt3, dig3, now3, expected=3,
        name="Workspace Renamed", timezone=None, policy_refs="[]",
    )
    assert outcome.succeeded


def test_CAP_19_sec01_end_to_end_and_repeatability(case):
    first = case.create_org("Repeat One")
    second = case.create_org("Repeat Two")
    assert first["org"] != second["org"] and first["binding"].approval_id != (
        second["binding"].approval_id
    )
    e = engine()
    try:
        with e.connect() as c:
            verify_db(c)
            assert c.execute(text(
                "SELECT count(*) FROM audit.events WHERE audit_event_id = ANY(:ids)"
            ), {"ids": list(first["events"]) + list(second["events"])}).scalar_one() == 6
            assert c.execute(text(
                "SELECT count(*) FROM organization.organizations "
                "WHERE organization_id IN (:a,:b)"
            ), {"a": first["org"], "b": second["org"]}).scalar_one() == 2
    finally:
        e.dispose()


def test_CAP_20_ordinary_identity_and_interop_preserved(identity_engine, management_engine):
    admin = engine()
    try:
        with admin.connect() as c:
            verify_db(c)
            canonical_sequences = c.execute(text(
                "SELECT sequence FROM audit.events WHERE scope_type='platform' "
                "AND organization_id IS NULL ORDER BY sequence"
            )).scalars().all()
            c.rollback()
    finally:
        admin.dispose()
    with identity_engine.connect() as c:
        assert c.execute(text("SHOW transaction_isolation")).scalar_one() == "read committed"
        assert tuple(c.execute(text(
            "SELECT session_user,current_user"
        )).one()) == ("eaag_s03_identity", "eaag_s03_identity")
        bound = c.execute(text(
            "SELECT upper_sequence,upper_digest FROM audit.fp005_platform_history_bound()"
        )).mappings().one()
        upper = int(bound["upper_sequence"])
        visible_sequences, after = [], 0
        while after < upper:
            page = c.execute(text(
                "SELECT * FROM audit.fp005_platform_history_page(:after,64,:upper)"
            ), {"after": after, "upper": upper}).mappings().all()
            if not page:
                break
            visible_sequences.extend(row["sequence"] for row in page)
            after = page[-1]["sequence"]
        assert visible_sequences == canonical_sequences
        c.rollback()
    with management_engine.connect().execution_options(
        isolation_level="SERIALIZABLE",
    ) as c:
        with pytest.raises(DBAPIError) as caught:
            c.execute(text("SELECT * FROM audit.fp005_platform_history_bound()"))
        assert caught.value.orig.sqlstate == "42501"
        c.rollback()

"""Actual ENG-LAB-001 PostgreSQL tests, never run against retained/shared targets.

All fixtures use exact test-owned identifiers inside rollback-only transactions.
Assertions are relative to the retained lab baseline (existing canonical Audit
history, existing membership rows) rather than assuming empty global tables.
"""

import json
import os
import secrets
from datetime import UTC, datetime
from uuid import uuid4

import pytest
from eaag_domain.audit import (
    ActorResolution,
    AuditEvent,
    AuditResource,
    EventType,
    Outcome,
    compute_digest,
)
from eaag_domain.governance import Scope
from eaag_domain.values import PrincipalReference, PrincipalType
from eaag_persistence.platform_audit import reconstruct_platform_history
from fp005_development_lab import CONFIG, STATE, engine, verify_db, verify_docker
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL
from sqlalchemy.exc import DBAPIError


def unique(prefix):
    return f"fp005lab-{prefix}-{uuid4().hex[:12]}"


@pytest.fixture
def identity():
    assert os.environ.get("EAAG_ENG_LAB_RUN") == "owned-fp005-s06"
    verify_docker()
    value = json.loads(STATE.read_bytes())
    result = create_engine(URL.create(
        "postgresql+psycopg", username="eaag_s03_identity", password=value["identity"],
        host=CONFIG["host"], port=CONFIG["port"], database=CONFIG["database"],
    ), echo=False, hide_parameters=True, connect_args={"connect_timeout": 5})
    try:
        yield result
    finally:
        result.dispose()


def test_LAB_01_actual_database_version_marker_and_repaired_ledger(identity):
    admin = engine()
    try:
        with admin.connect() as c:
            verify_db(c)
            assert c.execute(text(
                "SELECT version_num FROM s02_migrations.alembic_version"
            )).scalars().all() == ["fp005_008"]
            assert c.execute(text(
                "SELECT to_regprocedure('organization.fp005_context_candidates(text,text)') IS NULL"
            )).scalar_one() is False
    finally:
        admin.dispose()


def test_LAB_02_actual_identity_session_and_effective_principal(identity):
    with identity.connect() as c:
        assert tuple(c.execute(text(
            "SELECT session_user,current_user,current_setting('transaction_isolation')"
        )).one()) == ("eaag_s03_identity", "eaag_s03_identity", "read committed")


@pytest.mark.parametrize("table", [
    "organization.organizations", "organization.organization_memberships",
    "audit.events", "audit.outbox",
])
def test_LAB_03_actual_direct_tenant_and_audit_reads_denied(identity, table):
    with identity.connect() as c:
        with pytest.raises(DBAPIError) as caught:
            c.execute(text(f"SELECT * FROM {table} LIMIT 1"))
        assert caught.value.orig.sqlstate == "42501"
        c.rollback()


def test_LAB_04_actual_role_switch_denied(identity):
    with identity.connect() as c:
        with pytest.raises(DBAPIError) as caught:
            c.exec_driver_sql("SET ROLE eaag_s041_coordination")
        assert caught.value.orig.sqlstate == "42501"
        c.rollback()


PLATFORM_HISTORY_FIELDS = (
    "sequence", "audit_event_id", "schema_version", "event_type", "outcome",
    "principal_id", "principal_type", "scope_type", "organization_id", "workspace_id",
    "action", "resource_id", "resource_kind", "resource_revision", "reason_code",
    "request_id", "correlation_id", "actor_resolution", "previous_digest", "integrity_digest",
)


def _platform_history_projection(connection, *, identity_definer=False):
    if identity_definer:
        bound = connection.execute(text(
            "SELECT upper_sequence,upper_digest FROM audit.fp005_platform_history_bound()"
        )).mappings().one()
        upper = int(bound["upper_sequence"])
        rows, after = [], 0
        while after < upper:
            page = connection.execute(text(
                "SELECT * FROM audit.fp005_platform_history_page(:after,64,:upper)"
            ), {"after": after, "upper": upper}).mappings().all()
            if not page:
                break
            rows.extend(page)
            after = page[-1]["sequence"]
    else:
        rows = connection.execute(text(
            "SELECT * FROM audit.events WHERE scope_type='platform' "
            "AND organization_id IS NULL ORDER BY sequence"
        )).mappings().all()
    return [tuple(row[field] for field in PLATFORM_HISTORY_FIELDS) for row in rows]


APPEND_IDENTITY = (
    "SELECT * FROM audit.fp004_append_identity("
    ":id,:type,:occurred,:principal,:principal_type,:action,:outcome,:reason,"
    ":request,:correlation,:resolution,:previous,:digest)"
)


def test_LAB_05_actual_identity_history_definer_without_identity_substitution(identity):
    admin = engine()
    try:
        with admin.connect() as ac:
            verify_db(ac)
            canonical_before = _platform_history_projection(ac)
        with identity.connect() as c:
            assert tuple(c.execute(text(
                "SELECT session_user,current_user"
            )).one()) == ("eaag_s03_identity", "eaag_s03_identity")
            history_before = _platform_history_projection(c, identity_definer=True)
            assert history_before == canonical_before
            previous = history_before[-1][-1] if history_before else None
            baseline_sequence = history_before[-1][0] if history_before else 0
            suffix = uuid4().hex[:12]
            event = AuditEvent(
                f"fp005lab-lab05-{suffix}", EventType.RESOURCE_READ, datetime.now(UTC),
                Scope("platform"), "identity.read-self", Outcome.SUCCEEDED,
                "controlled-identity", f"fp005lab-lab05-req-{suffix}",
                f"fp005lab-lab05-corr-{suffix}", "internal",
                ActorResolution.AUTHENTICATED,
                principal=PrincipalReference(
                    f"fp005lab-lab05-actor-{suffix}", PrincipalType.HUMAN_USER,
                ),
            )
            digest = compute_digest(event)
            result = c.execute(text(APPEND_IDENTITY), {
                "id": event.audit_event_id, "type": event.event_type.value,
                "occurred": event.occurred_at, "principal": event.principal.principal_id,
                "principal_type": event.principal.principal_type.value,
                "action": event.action, "outcome": event.outcome.value,
                "reason": event.reason_code, "request": event.request_id,
                "correlation": event.correlation_id, "resolution": "authenticated",
                "previous": previous, "digest": digest,
            }).one()
            assert result.accepted_sequence > baseline_sequence
            assert result.accepted_previous_digest == previous
            # The authorized canonical-history capability validates every
            # platform event's mandatory outbox row (present, pending,
            # attempts=0, no claim) inside this same uncommitted transaction.
            # Identity has no direct outbox table privilege, and an independent
            # READ COMMITTED observer cannot see this uncommitted transaction.
            history_after = _platform_history_projection(c, identity_definer=True)
            assert len(history_after) == len(history_before) + 1
            assert history_after[:-1] == history_before
            assert history_after[-1] == (
                result.accepted_sequence, event.audit_event_id, event.schema_version,
                event.event_type.value, event.outcome.value,
                event.principal.principal_id, event.principal.principal_type.value,
                "platform", None, None, event.action, None, None, None,
                event.reason_code, event.request_id, event.correlation_id,
                event.actor_resolution.value, previous, digest,
            )
            assert tuple(c.execute(text(
                "SELECT session_user,current_user"
            )).one()) == ("eaag_s03_identity", "eaag_s03_identity")
            with pytest.raises(DBAPIError) as old_history:
                with c.begin_nested():
                    c.execute(text("SELECT * FROM audit.fp004_platform_history()"))
            assert old_history.value.orig.sqlstate == "42501"
            c.rollback()
        with admin.connect() as ac:
            verify_db(ac)
            assert _platform_history_projection(ac) == canonical_before
            assert ac.execute(text(
                "SELECT count(*) FROM audit.events WHERE audit_event_id=:id"
            ), {"id": event.audit_event_id}).scalar_one() == 0
            assert ac.execute(text(
                "SELECT count(*) FROM audit.outbox WHERE audit_event_id=:id"
            ), {"id": event.audit_event_id}).scalar_one() == 0
        with identity.connect() as c:
            c.begin()
            try:
                for statement, parameters in (
                    ("SELECT * FROM audit.events LIMIT 1", {}),
                    ("SELECT * FROM audit.outbox LIMIT 1", {}),
                    (
                        "INSERT INTO audit.events(audit_event_id) VALUES (:id)",
                        {"id": event.audit_event_id},
                    ),
                    (
                        "INSERT INTO audit.outbox(audit_event_id) VALUES (:id)",
                        {"id": event.audit_event_id},
                    ),
                ):
                    with pytest.raises(DBAPIError) as caught:
                        with c.begin_nested():
                            c.execute(text(statement), parameters)
                    assert caught.value.orig.sqlstate == "42501"
                    assert c.execute(text("SELECT 1")).scalar_one() == 1
            finally:
                c.rollback()
    finally:
        admin.dispose()


def test_LAB_06_actual_identity_history_wrong_isolation_denied(identity):
    with identity.connect().execution_options(isolation_level="SERIALIZABLE") as c:
        with pytest.raises(DBAPIError) as caught:
            c.execute(text("SELECT * FROM audit.fp005_platform_history_bound()"))
        assert caught.value.orig.sqlstate == "42501"
        c.rollback()


def test_LAB_07_actual_role_and_function_properties(identity):
    with identity.connect() as c:
        assert tuple(c.execute(text(
            "SELECT rolsuper,rolbypassrls,rolinherit,"
            "EXISTS(SELECT 1 FROM pg_auth_members WHERE member=r.oid) "
            "FROM pg_roles r WHERE rolname=current_user"
        )).one()) == (False, False, False, False)
        assert tuple(c.execute(text(
            "SELECT p.prosecdef,r.rolname,p.proconfig,"
            "EXISTS(SELECT 1 FROM aclexplode(coalesce(p.proacl,acldefault('f',p.proowner))) a "
            "WHERE a.grantee=0 AND a.privilege_type='EXECUTE') "
            "FROM pg_proc p JOIN pg_roles r ON r.oid=p.proowner "
            "WHERE p.oid='audit.fp004_platform_history()'::regprocedure"
        )).one()) == (True, "eaag_s06_audit_writer", ["search_path=pg_catalog"], False)


def test_LAB_08_actual_private_management_execution_denied(identity):
    with identity.connect() as c:
        with pytest.raises(DBAPIError) as caught:
            c.execute(text(
                "SELECT * FROM organization.fp005_resource_org_get(:org)"
            ), {"org": unique("org")})
        assert caught.value.orig.sqlstate == "42501"
        c.rollback()


def test_LAB_09_actual_real_subject_guard_rejection_not_a_predicate_model(identity):
    suffix = uuid4().hex[:12]
    subject = f"fp005lab-lab09-subject-{suffix}"
    org = f"fp005lab-lab09-org-{suffix}"
    admin = engine()
    try:
        with admin.connect() as c:
            verify_db(c)
            c.execute(text(
                "INSERT INTO identity.principals VALUES "
                "(:id,'human-user','Synthetic Subject','active',1)"
            ), {"id": subject})
            c.execute(text(
                "INSERT INTO organization.organizations VALUES "
                "(:id,'Synthetic Organization',:subject,'human-user','active',1,"
                "now(),now(),'UTC','en',NULL,NULL)"
            ), {"id": org, "subject": subject})
            with pytest.raises(DBAPIError) as caught:
                c.execute(text(
                    "INSERT INTO organization.organization_memberships VALUES "
                    "(:org,:subject,'active',1)"
                ), {"org": org, "subject": subject})
            assert caught.value.orig.sqlstate == "42501"
            c.rollback()
        with admin.connect() as c:
            verify_db(c)
            assert c.execute(text(
                "SELECT count(*) FROM identity.principals WHERE principal_id=:id"
            ), {"id": subject}).scalar_one() == 0
            assert c.execute(text(
                "SELECT count(*) FROM organization.organizations WHERE organization_id=:id"
            ), {"id": org}).scalar_one() == 0
    finally:
        admin.dispose()


def test_LAB_10_actual_repaired_candidates_shape_and_private_permissions(identity):
    admin = engine()
    digest = secrets.token_hex(32)
    try:
        with admin.connect() as c:
            verify_db(c)
            assert tuple(c.execute(text(
                "SELECT pg_get_function_result(p.oid),p.prosecdef,p.proconfig,r.rolname "
                "FROM pg_proc p JOIN pg_roles r ON r.oid=p.proowner "
                "WHERE p.oid='organization.fp005_context_candidates(text,text)'::regprocedure"
            )).one()) == (
                "TABLE(organization_id character varying, workspace_id character varying)",
                False, ["search_path=pg_catalog"], "eaag_s02_owner",
            )
            assert c.execute(text(
                "SELECT * FROM organization.fp005_context_candidates(:digest,NULL)"
            ), {"digest": digest}).all() == []
            assert c.execute(text(
                "SELECT has_function_privilege('eaag_s03_identity',"
                "'organization.fp005_context_candidates(text,text)','EXECUTE')"
            )).scalar_one() is False
            c.rollback()
        with identity.connect() as c:
            with pytest.raises(DBAPIError) as caught:
                c.execute(text(
                    "SELECT * FROM organization.fp005_context_candidates(:digest,NULL)"
                ), {"digest": digest})
            assert caught.value.orig.sqlstate == "42501"
            c.rollback()
    finally:
        admin.dispose()


def test_LAB_11_actual_union_alias_root_cause_without_historical_rewrite(identity):
    admin = engine()
    query = (
        "SELECT m.organization_id,NULL::varchar {alias} "
        "FROM organization.organization_memberships m UNION ALL "
        "SELECT wm.organization_id,wm.workspace_id FROM organization.workspace_memberships wm "
        "ORDER BY organization_id,workspace_id LIMIT 1025"
    )
    suffix = uuid4().hex[:12]
    principal = f"fp005lab-lab11-principal-{suffix}"
    org_a = f"fp005lab-lab11-org-{suffix}-a"
    org_b = f"fp005lab-lab11-org-{suffix}-b"
    ws_a = f"fp005lab-lab11-ws-{suffix}-a"
    ws_z = f"fp005lab-lab11-ws-{suffix}-z"
    ws_b = f"fp005lab-lab11-ws-{suffix}-b"
    try:
        with admin.connect() as c:
            verify_db(c)
            global_counts_before = tuple(c.execute(text(
                "SELECT (SELECT count(*) FROM organization.organization_memberships),"
                "(SELECT count(*) FROM organization.workspace_memberships)"
            )).one())
            with pytest.raises(DBAPIError) as caught:
                c.exec_driver_sql(query.format(alias=""))
            assert caught.value.orig.sqlstate == "42703"
            c.rollback()
            for org in (org_a, org_b):
                c.execute(text(
                    "INSERT INTO organization.organizations "
                    "(organization_id,name,owner_id,owner_type,status,version,"
                    "created_at,updated_at,business_timezone,locale,"
                    "retention_policy_ref,locality_policy_ref) "
                    "VALUES (:org,:name,:owner,'human-user','active',1,"
                    "now(),now(),'UTC','en',NULL,NULL)"
                ), {"org": org, "name": "Synthetic LAB-11 Organization", "owner": principal})
                c.execute(text(
                    "INSERT INTO organization.organization_memberships "
                    "(organization_id,principal_id,status,version) "
                    "VALUES (:org,:principal,'active',1)"
                ), {"org": org, "principal": principal})
            for org, workspace in ((org_a, ws_a), (org_a, ws_z), (org_b, ws_b)):
                c.execute(text(
                    "INSERT INTO organization.workspaces "
                    "(workspace_id,organization_id,name,owner_id,owner_type,status,version,"
                    "created_at,updated_at,business_timezone,policy_refs) "
                    "VALUES (:ws,:org,:name,:owner,'human-user','active',1,"
                    "now(),now(),'UTC','[]'::jsonb)"
                ), {
                    "ws": workspace, "org": org, "name": "Synthetic LAB-11 Workspace",
                    "owner": principal,
                })
                c.execute(text(
                    "INSERT INTO organization.workspace_memberships "
                    "(organization_id,workspace_id,principal_id,status,version) "
                    "VALUES (:org,:ws,:principal,'active',1)"
                ), {"org": org, "ws": workspace, "principal": principal})
            corrected = (
                "SELECT m.organization_id,NULL::varchar AS workspace_id "
                "FROM organization.organization_memberships m "
                "WHERE m.principal_id=:principal UNION ALL "
                "SELECT wm.organization_id,wm.workspace_id "
                "FROM organization.workspace_memberships wm "
                "WHERE wm.principal_id=:principal "
                "ORDER BY organization_id,workspace_id LIMIT 1025"
            )
            result = c.execute(text(corrected), {"principal": principal})
            assert list(result.keys()) == ["organization_id", "workspace_id"]
            assert [tuple(row) for row in result.all()] == [
                (org_a, ws_a), (org_a, ws_z), (org_a, None),
                (org_b, ws_b), (org_b, None),
            ]
            c.rollback()
        with admin.connect() as c:
            verify_db(c)
            global_counts_after = tuple(c.execute(text(
                "SELECT (SELECT count(*) FROM organization.organization_memberships),"
                "(SELECT count(*) FROM organization.workspace_memberships)"
            )).one())
            assert global_counts_after == global_counts_before
            assert c.execute(text(
                "SELECT count(*) FROM organization.organizations "
                "WHERE organization_id IN (:a,:b)"
            ), {"a": org_a, "b": org_b}).scalar_one() == 0
            assert c.execute(text(
                "SELECT count(*) FROM organization.workspaces "
                "WHERE organization_id IN (:a,:b)"
            ), {"a": org_a, "b": org_b}).scalar_one() == 0
            assert c.execute(text(
                "SELECT count(*) FROM organization.organization_memberships "
                "WHERE principal_id=:principal"
            ), {"principal": principal}).scalar_one() == 0
            assert c.execute(text(
                "SELECT count(*) FROM organization.workspace_memberships "
                "WHERE principal_id=:principal"
            ), {"principal": principal}).scalar_one() == 0
    finally:
        admin.dispose()


APPEND_MANAGEMENT = (
    "SELECT * FROM audit.fp005_append_management("
    ":id,:event_type,:occurred,:principal,:principal_type,:action,:outcome,"
    ":reason,:request,:correlation,:resolution,:resource,:kind,:revision,:previous,:digest)"
)


def _canonical_platform_head(connection):
    connection.execute(text("SELECT pg_advisory_xact_lock(310016)"))
    row = connection.execute(text(
        "SELECT sequence,integrity_digest FROM audit.events "
        "WHERE scope_type='platform' AND organization_id IS NULL "
        "ORDER BY sequence DESC LIMIT 1"
    )).one_or_none()
    return (int(row[0]), row[1]) if row is not None else (0, None)


def _r02_event(kind, suffix):
    unresolved = kind == "unresolved"
    success = kind == "success"
    request = f"fp005lab-r02-req-{suffix}"
    correlation = f"fp005lab-r02-corr-{suffix}"
    principal = None if unresolved else PrincipalReference(
        f"fp005lab-r02-actor-{kind}-{suffix}", PrincipalType.HUMAN_USER,
    )
    resource = AuditResource(
        f"fp005lab-r02-org-{suffix}", "organization",
    ) if success else None
    event = AuditEvent(
        f"fp005lab-r02-{kind}-{suffix}",
        EventType.AUTHENTICATION if unresolved else (
            EventType.ORGANIZATION_CHANGE if success else EventType.AUTHORIZATION_DENIED
        ),
        datetime.now(UTC), Scope("platform"),
        "identity.http.denial" if unresolved else "organization.create",
        Outcome.SUCCEEDED if success else Outcome.DENIED,
        "controlled-management",
        request, correlation, "internal",
        ActorResolution.UNRESOLVED if unresolved else ActorResolution.AUTHENTICATED,
        principal=principal, resource=resource,
    )
    return event


def _r02_parameters(event, previous):
    return {
        "id": event.audit_event_id,
        "event_type": event.event_type.value,
        "occurred": event.occurred_at,
        "principal": event.principal.principal_id if event.principal else None,
        "principal_type": (
            event.principal.principal_type.value if event.principal else None
        ),
        "action": event.action,
        "outcome": event.outcome.value,
        "reason": event.reason_code,
        "request": event.request_id,
        "correlation": event.correlation_id,
        "resolution": event.actor_resolution.value,
        "resource": event.resource.resource_id if event.resource else None,
        "kind": event.resource.kind if event.resource else None,
        "revision": event.resource.revision if event.resource else None,
        "previous": previous,
        "digest": compute_digest(event),
    }


@pytest.mark.parametrize("kind", ["success", "denied", "unresolved"])
def test_R02_actual_case_branches_and_canonical_audit_record(identity, kind):
    admin = engine()
    suffix = uuid4().hex[:12]
    try:
        with admin.connect() as c:
            verify_db(c)
            baseline_sequence, previous = _canonical_platform_head(c)
            event = _r02_event(kind, suffix)
            parameters = _r02_parameters(event, previous)
            if event.principal is not None:
                c.execute(text(
                    "INSERT INTO identity.principals VALUES "
                    "(:id,'human-user','Synthetic R02 Subject','active',1)"
                ), {"id": event.principal.principal_id})
            assert c.execute(text("SHOW transaction_isolation")).scalar_one() == (
                "read committed"
            )
            result = c.execute(text(APPEND_MANAGEMENT), parameters).one()
            assert result.accepted_previous_digest == previous
            assert result.accepted_sequence > baseline_sequence
            stored = c.execute(text(
                "SELECT sequence,audit_event_id,schema_version,event_type,occurred_at,"
                "principal_id,principal_type,scope_type,organization_id,workspace_id,"
                "action,outcome,reason_code,request_id,correlation_id,classification,"
                "actor_resolution,resource_id,resource_kind,resource_revision,"
                "previous_digest,integrity_digest FROM audit.events WHERE audit_event_id=:id"
            ), {"id": event.audit_event_id}).mappings().one()
            assert stored["sequence"] == result.accepted_sequence
            assert stored["audit_event_id"] == event.audit_event_id
            assert stored["schema_version"] == event.schema_version
            assert stored["event_type"] == event.event_type.value
            assert stored["occurred_at"].astimezone(UTC) == event.occurred_at
            assert stored["principal_id"] == parameters["principal"]
            assert stored["principal_type"] == parameters["principal_type"]
            assert stored["scope_type"] == "platform"
            assert stored["organization_id"] is None and stored["workspace_id"] is None
            assert stored["action"] == event.action
            assert stored["outcome"] == event.outcome.value
            assert stored["reason_code"] == event.reason_code
            assert stored["request_id"] == event.request_id
            assert stored["correlation_id"] == event.correlation_id
            assert stored["classification"] == "internal"
            assert stored["actor_resolution"] == event.actor_resolution.value
            assert stored["resource_id"] == parameters["resource"]
            assert stored["resource_kind"] == parameters["kind"]
            assert stored["resource_revision"] == parameters["revision"]
            assert stored["previous_digest"] == previous
            assert stored["integrity_digest"] == compute_digest(event)
            assert tuple(c.execute(text(
                "SELECT delivery_state,attempts FROM audit.outbox "
                "WHERE audit_event_id=:id"
            ), {"id": event.audit_event_id}).one()) == ("pending", 0)
            rows = c.execute(text(
                "SELECT * FROM audit.events WHERE scope_type='platform' "
                "AND organization_id IS NULL ORDER BY sequence"
            )).mappings().all()
            records = reconstruct_platform_history(rows)
            assert records[-1].sequence == result.accepted_sequence
            assert records[-1].previous_digest == previous
            assert records[-1].integrity_digest == compute_digest(event)
            c.rollback()
        with admin.connect() as c:
            verify_db(c)
            assert c.execute(text(
                "SELECT count(*) FROM audit.events WHERE audit_event_id=:id"
            ), {"id": event.audit_event_id}).scalar_one() == 0
            assert c.execute(text(
                "SELECT count(*) FROM audit.outbox WHERE audit_event_id=:id"
            ), {"id": event.audit_event_id}).scalar_one() == 0
            if parameters["principal"] is not None:
                assert c.execute(text(
                    "SELECT count(*) FROM identity.principals WHERE principal_id=:id"
                ), {"id": parameters["principal"]}).scalar_one() == 0
            if baseline_sequence:
                assert tuple(c.execute(text(
                    "SELECT sequence,integrity_digest FROM audit.events "
                    "WHERE scope_type='platform' AND organization_id IS NULL "
                    "ORDER BY sequence DESC LIMIT 1"
                )).one()) == (baseline_sequence, previous)
            else:
                assert c.execute(text(
                    "SELECT count(*) FROM audit.events WHERE scope_type='platform'"
                )).scalar_one() == 0
    finally:
        admin.dispose()


@pytest.mark.parametrize("outcome,event_type,resource", [
    ("denied", "authorization-denied", "fp005lab-r02-org"),
    ("succeeded", "authentication", None),
])
def test_R02_actual_case_predicates_still_reject_invalid_bindings(
    identity, outcome, event_type, resource,
):
    admin = engine()
    suffix = uuid4().hex[:12]
    try:
        with admin.connect() as c:
            verify_db(c)
            _, current_head = _canonical_platform_head(c)
            parameters = {
                "id": f"fp005lab-r02-invalid-{outcome}-{suffix}",
                "event_type": event_type,
                "occurred": datetime.now(UTC),
                "principal": f"fp005lab-r02-actor-{suffix}",
                "principal_type": "human-user",
                "action": "organization.create",
                "outcome": outcome,
                "reason": "controlled-management",
                "request": f"fp005lab-r02-req-{suffix}",
                "correlation": f"fp005lab-r02-corr-{suffix}",
                "resolution": "authenticated",
                "resource": f"fp005lab-r02-org-{suffix}" if resource else None,
                "kind": "organization" if resource else None,
                "revision": None,
                "previous": current_head,
                "digest": "0" * 64,
            }
            with pytest.raises(DBAPIError) as caught:
                c.execute(text(APPEND_MANAGEMENT), parameters)
            assert caught.value.orig.sqlstate == "23514"
            c.rollback()
        with admin.connect() as c:
            verify_db(c)
            assert c.execute(text(
                "SELECT count(*) FROM audit.events WHERE audit_event_id=:id"
            ), {"id": parameters["id"]}).scalar_one() == 0
    finally:
        admin.dispose()


def test_R02_actual_stale_or_incorrect_audit_head_rejected(identity):
    admin = engine()
    try:
        for mode in ("missing_head", "wrong_digest"):
            suffix = uuid4().hex[:12]
            event = _r02_event("success", suffix)
            with admin.connect() as c:
                verify_db(c)
                baseline_sequence, current_head = _canonical_platform_head(c)
                if mode == "missing_head":
                    bad_previous = None if current_head is not None else "0" * 64
                else:
                    bad_previous = "0" * 64 if current_head != "0" * 64 else "1" * 64
                assert bad_previous != current_head
                parameters = _r02_parameters(event, bad_previous)
                assert c.execute(text("SHOW transaction_isolation")).scalar_one() == (
                    "read committed"
                )
                with pytest.raises(DBAPIError) as caught:
                    c.execute(text(APPEND_MANAGEMENT), parameters)
                assert caught.value.orig.sqlstate == "40001"
                c.rollback()
            with admin.connect() as c:
                verify_db(c)
                assert c.execute(text(
                    "SELECT count(*) FROM audit.events WHERE audit_event_id=:id"
                ), {"id": event.audit_event_id}).scalar_one() == 0
                assert c.execute(text(
                    "SELECT count(*) FROM audit.outbox WHERE audit_event_id=:id"
                ), {"id": event.audit_event_id}).scalar_one() == 0
                assert _canonical_platform_head(c) == (baseline_sequence, current_head)
                c.rollback()
    finally:
        admin.dispose()

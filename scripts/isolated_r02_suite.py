"""Committed synthetic fixtures and independently authenticated R02 probes.

Factories are provided by the attested Owner runner, never by product APIs.
Each scenario gets new identifiers; revocation never restores revoked records.
"""
from datetime import datetime
from types import SimpleNamespace
from uuid import uuid4

from sqlalchemy import text

from eaag_application.coordination.organization_management import Page
from eaag_application.reference_data import TIMEZONE_IDS, timezone_dataset
from eaag_domain.governance import Scope
from eaag_domain.identity import AccountStatus, Principal
from eaag_domain.organizations import MembershipStatus, OrganizationMembership
from eaag_domain.values import (
    ConcurrencyVersion, OrganizationId, PrincipalReference, PrincipalType, ResourceName,
)
from eaag_persistence.acc01_diagnostics import safe_sqlstate
from eaag_persistence.memory_management import MemoryManagementTransaction
from isolated_validation import require

WRITER = "eaag_s041_coordination"
TABLES = {
    "organization.organizations": ("organization_id",),
    "organization.organization_memberships": ("organization_id",),
    "governance.roles": ("organization_id",),
    "governance.role_permissions": ("organization_id",),
    "governance.assignments": ("organization_id",),
}


def provision_capability(connection, password, run_id):
    """Only invoked after fresh validation ownership/SQL attestation.

    Policies are validation-only and restrict the non-runtime login to this run's
    synthetic Organization prefix. Existing policies, triggers and FORCE RLS are
    not removed, disabled or rewritten. Runtime grants/memberships are untouched.
    """
    from psycopg import sql
    prefix = "iv-" + run_id.removeprefix("nexus-val-") + "-"
    connection.exec_driver_sql(
        "GRANT USAGE ON SCHEMA organization,governance,identity TO eaag_s041_coordination;"
        "GRANT SELECT,INSERT ON identity.principals,identity.credentials,identity.sessions "
        "TO eaag_s041_coordination;"
        "GRANT UPDATE(revoked) ON identity.sessions TO eaag_s041_coordination;"
        "GRANT EXECUTE ON FUNCTION organization.valid_identifier(text),"
        "organization.valid_timezone(text) TO eaag_s041_coordination"
    )
    for table in TABLES:
        connection.exec_driver_sql(
            f"GRANT SELECT,INSERT ON {table} TO {WRITER}"
        )
        if table in ("organization.organization_memberships", "governance.assignments"):
            connection.exec_driver_sql(f"GRANT UPDATE(status,version) ON {table} TO {WRITER}")
        # Prefix is derived exclusively from an already validated UUID hex run ID.
        connection.exec_driver_sql(
            f"CREATE POLICY validation_fixture_scope ON {table} TO {WRITER} "
            f"USING (left(organization_id,{len(prefix)})='{prefix}') "
            f"WITH CHECK (left(organization_id,{len(prefix)})='{prefix}')"
        )
    # No superuser/BYPASSRLS, inheritance, memberships, CREATE or owner privilege.
    with connection.connection.driver_connection.cursor() as cursor:
        cursor.execute(sql.SQL("ALTER ROLE {} LOGIN PASSWORD {}").format(
            sql.Identifier(WRITER), sql.Literal(password)))
    connection.exec_driver_sql(f"GRANT CONNECT ON DATABASE {connection.engine.url.database} TO {WRITER}")


def fixture(connection, run_id, step=lambda value: None):
    prefix = "iv-" + run_id.removeprefix("nexus-val-") + "-" + uuid4().hex[:12]
    org, other, actor = prefix + "-org", prefix + "-other", prefix + "-actor"
    definitions = [
        (actor, "Actor", "human-user", "active", "active", org),
        (prefix + "-a", "ALPHA فارسی", "human-user", "active", "active", org),
        (prefix + "-b", "Beta literal_%", "human-user", "active", "active", org),
        (prefix + "-disabled", "Disabled", "human-user", "disabled", "active", org),
        (prefix + "-revoked", "Revoked", "human-user", "active", "revoked", org),
        (prefix + "-service", "Service", "service-account", "active", "active", org),
        (prefix + "-foreign", "Foreign", "human-user", "active", "active", other),
    ]
    # Memberships are always created while principals are active. Desired
    # terminal states are then reached through valid lifecycle operations.
    step("fixture-principals-memberships")
    for key, name, kind, _, _, _ in definitions:
        connection.execute(text(
            "INSERT INTO identity.principals(principal_id,display_name,principal_type,status,version)"
            " VALUES(:id,:name,:kind,'active',1)"
        ), {"id": key, "name": name, "kind": kind})
    step("fixture-organizations")
    for oid in (org, other):
        connection.execute(text("""
            INSERT INTO organization.organizations
            (organization_id,name,owner_id,owner_type,status,version,created_at,
             updated_at,business_timezone,locale)
            VALUES(:org,'Isolated integration fixture',:actor,'human-user','active',1,
              transaction_timestamp(),transaction_timestamp(),'UTC','en')
        """), {"org": oid, "actor": actor})
    step("fixture-principals-memberships")
    principals, memberships = {}, {}
    for key, name, kind, status, member_status, oid in definitions:
        connection.execute(text(
            "INSERT INTO organization.organization_memberships"
            "(organization_id,principal_id,status,version) VALUES(:org,:id,'active',1)"
        ), {"org": oid, "id": key})
        if member_status == "revoked":
            connection.execute(text(
                "UPDATE organization.organization_memberships SET status='revoked',version=version+1"
                " WHERE organization_id=:org AND principal_id=:id"
            ), {"org": oid, "id": key})
        if status == "disabled":
            connection.execute(text("SELECT identity.disable_coordinated(:id,:kind,1)"),
                               {"id": key, "kind": kind})
        principals[key] = Principal(
            PrincipalReference(key, PrincipalType(kind)), ResourceName(name),
            AccountStatus(status), ConcurrencyVersion(2 if status == "disabled" else 1))
        memberships[(OrganizationId(oid), key)] = OrganizationMembership(
            OrganizationId(oid), key, MembershipStatus(member_status),
            ConcurrencyVersion(2 if member_status == "revoked" else 1))
    digest = uuid4().hex + uuid4().hex
    step("fixture-credentials")
    connection.execute(text("""
        INSERT INTO identity.credentials(principal_id,verifier,version)
        VALUES(:actor,'$argon2id$isolated-fixture-not-a-login-verifier',1)
    """), {"actor": actor})
    step("fixture-sessions")
    connection.execute(text("""
        INSERT INTO identity.sessions
        (digest,session_id,principal_id,credential_version,issuer,audience,
         issued_at,expires_at,idle_expires_at)
        VALUES(:digest,:session,:actor,1,'eaag-local-isolated','eaag-isolated',
         transaction_timestamp()-interval '1 minute',transaction_timestamp()+interval '1 hour',
         transaction_timestamp()+interval '30 minutes')
    """), {"digest": digest, "session": prefix + "-session", "actor": actor})
    step("fixture-governance")
    for statement in (
        "INSERT INTO governance.roles(organization_id,role_id,name,scope_type,version)"
        " VALUES(:org,:role,'Isolated fixture','organization',1)",
        "INSERT INTO governance.role_permissions(organization_id,role_id,permission_id,scope_type)"
        " VALUES(:org,:role,'workspace.create','organization')",
        "INSERT INTO governance.assignments"
        "(organization_id,assignment_id,principal_id,principal_type,role_id,scope_type,version,status)"
        " VALUES(:org,:assignment,:actor,'human-user',:role,'organization',1,'active')",
    ):
        connection.execute(text(statement), {"org": org, "role": prefix + "-role",
                           "assignment": prefix + "-assignment", "actor": actor})
    memory = MemoryManagementTransaction(None, None)
    memory.state = SimpleNamespace(organization_members=memberships)
    memory.idtx = SimpleNamespace(principal=principals.get)
    return dict(org=org, other=other, actor=actor, digest=digest, prefix=prefix, memory=memory)


QUERY = text("SELECT organization.acc01_principal_discovery(:digest,:org,:search,:offset,:limit)")


def parameters(fixture, **overrides):
    return {"digest": fixture["digest"], "org": fixture["org"], "search": "", "offset": 0,
            "limit": 25, **overrides}


def denied(connection, statement, params, expected):
    nested = connection.begin_nested()
    observed = None
    try:
        connection.execute(statement, params)
    except Exception as error:
        observed = safe_sqlstate(error)
    finally:
        nested.rollback()
    require(observed == expected, "authorization-denial")


def projection(connection, fixture, step=lambda value: None):
    scope = Scope("organization", OrganizationId(fixture["org"]))
    step("positive-principal-projection")
    cases = 0
    for search in ("", "alpha", "فارسی", "_%", "does-not-exist", fixture["prefix"] + "-b"):
        for offset, limit in ((0, 25), (0, 1), (1, 1), (10000, 25)):
            expected, total = fixture["memory"].principal_candidates(scope, Page(offset, limit, search))
            actual = connection.execute(QUERY, parameters(
                fixture, search=search, offset=offset, limit=limit)).scalar_one()
            require(actual == {"items": list(expected), "total": total}, "principal-projection")
            cases += 1
    step("negative-authorization")
    for params, state in (
        (parameters(fixture, org=fixture["other"]), "42501"),
        (parameters(fixture, digest="0" * 64), "42501"),
        (parameters(fixture, limit=26), "23514"),
    ):
        denied(connection, QUERY, params, state)
    step("direct-access-denial")
    for statement in (
        "SELECT principal_id FROM organization.organization_memberships",
        "SELECT * FROM identity.acc01_active_human_summary('synthetic')",
    ):
        denied(connection, text(statement), {}, "42501")
    step("timezone-catalogue")
    available = set(connection.exec_driver_sql("SELECT name FROM pg_catalog.pg_timezone_names").scalars())
    require(set(TIMEZONE_IDS) <= available, "timezone-identifiers")
    step("timezone-offset-parity")
    for instant in ("2026-01-15T00:00:00+00:00", "2026-07-15T00:00:00+00:00"):
        for item in timezone_dataset(datetime.fromisoformat(instant))["items"]:
            seconds = connection.execute(text("""
                SELECT extract(epoch FROM (timezone(:zone,CAST(:at AS timestamptz))-
                timezone('UTC',CAST(:at AS timestamptz))))::integer
            """), {"zone": item["id"], "at": instant}).scalar_one()
            require(seconds == item["offsetSeconds"], "timezone-offset-parity")
    return {"principalCases": cases, "timezoneOffsetInstants": 2, "denialCases": 5,
            "timezoneIdentifiers": len(TIMEZONE_IDS)}


MUTATIONS = (
    "UPDATE governance.assignments SET status='revoked',version=version+1 WHERE assignment_id=:key",
    "UPDATE organization.organization_memberships SET status='revoked',version=version+1 "
    "WHERE organization_id=:org AND principal_id=:actor",
    "UPDATE identity.sessions SET revoked=true WHERE digest=:digest",
)


def revoke(connection, fixture, index):
    connection.execute(text(MUTATIONS[index]), {
        "key": fixture["prefix"] + "-assignment", "org": fixture["org"],
        "actor": fixture["actor"], "digest": fixture["digest"],
    })

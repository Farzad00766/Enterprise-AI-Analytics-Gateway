"""Rollback-only R02 PostgreSQL/Memory projection parity, Owner upgrade invokes.

No CLI, connection creation, credential generation or committed fixture writes.
Only called after the R02 upgrade's task/cluster/ledger guards. Synthetic
Identity/session rows are test fixtures, never credentials usable for login.
"""
from types import SimpleNamespace
from uuid import uuid4

from sqlalchemy import text

from eaag_application.coordination.organization_management import Page
from eaag_application.reference_data import TIMEZONE_IDS, timezone_dataset
from eaag_domain.errors import AuthorizationDenied
from eaag_domain.governance import Scope
from eaag_domain.identity import AccountStatus, Principal
from eaag_domain.organizations import MembershipStatus, OrganizationMembership
from eaag_domain.values import (
    ConcurrencyVersion, OrganizationId, PrincipalReference, PrincipalType, ResourceName,
)
from eaag_persistence.memory_management import MemoryManagementTransaction
from eaag_persistence.acc01_diagnostics import safe_sqlstate


def require(value):
    if not value:
        raise AuthorizationDenied("R02 projection parity failed")


def verify_parity(connection):
    """All fixture writes and SET ROLE changes are unconditionally rolled back."""
    savepoint = connection.begin_nested()
    prefix = "r02-" + uuid4().hex
    org, other = prefix + "-org", prefix + "-other"
    actor = prefix + "-actor"
    digest = uuid4().hex + uuid4().hex
    definitions = [
        (actor, "Actor", "human-user", "active", "active", org),
        (prefix + "-a", "ALPHA فارسی", "human-user", "active", "active", org),
        (prefix + "-b", "Beta literal_%", "human-user", "active", "active", org),
        (prefix + "-disabled", "Disabled", "human-user", "disabled", "active", org),
        (prefix + "-revoked", "Revoked", "human-user", "active", "revoked", org),
        (prefix + "-service", "Service", "service-account", "active", "active", org),
        (prefix + "-foreign", "Foreign", "human-user", "active", "active", other),
    ]
    step = "fixture-setup"
    try:
        step = "fixture-organizations"
        for org_id in (org, other):
            connection.execute(text("""
              INSERT INTO organization.organizations
              (organization_id,name,owner_id,owner_type,status,version,created_at,
               updated_at,business_timezone,locale)
              VALUES (:org,'R02 rollback fixture',:actor,'human-user','active',1,
                      transaction_timestamp(),transaction_timestamp(),'UTC','en')
            """), {"org": org_id, "actor": actor})
        step = "fixture-principals-memberships"
        principals, memberships = {}, {}
        for key, name, kind, status, member_status, org_id in definitions:
            connection.execute(text("""
              INSERT INTO identity.principals
              (principal_id,display_name,principal_type,status,version)
              VALUES (:id,:name,:kind,:status,1)
            """), {"id": key, "name": name, "kind": kind, "status": status})
            connection.execute(text("""
              INSERT INTO organization.organization_memberships
              (organization_id,principal_id,status,version) VALUES (:org,:id,:status,1)
            """), {"org": org_id, "id": key, "status": member_status})
            principals[key] = Principal(
                PrincipalReference(key, PrincipalType(kind)), ResourceName(name),
                AccountStatus(status), ConcurrencyVersion(1),
            )
            memberships[(OrganizationId(org_id), key)] = OrganizationMembership(
                OrganizationId(org_id), key, MembershipStatus(member_status), ConcurrencyVersion(1),
            )
        step = "fixture-credentials"
        connection.execute(text("""
          INSERT INTO identity.credentials(principal_id,verifier,version)
          VALUES (:actor,'$argon2id$rollback-only-not-a-login-verifier',1)
        """), {"actor": actor})
        step = "fixture-sessions"
        connection.execute(text("""
          INSERT INTO identity.sessions
          (digest,session_id,principal_id,credential_version,issuer,audience,
           issued_at,expires_at,idle_expires_at)
          VALUES (:digest,:session,:actor,1,'eaag-local-isolated','eaag-isolated',
            transaction_timestamp()-interval '1 minute',transaction_timestamp()+interval '1 hour',
            transaction_timestamp()+interval '30 minutes')
        """), {"digest": digest, "session": prefix + "-session", "actor": actor})
        step = "fixture-governance"
        connection.execute(text("""
          INSERT INTO governance.roles(organization_id,role_id,name,scope_type,version)
          VALUES (:org,:role,'R02 rollback fixture','organization',1)
        """), {"org": org, "role": prefix + "-role"})
        connection.execute(text("""
          INSERT INTO governance.role_permissions(organization_id,role_id,permission_id,scope_type)
          VALUES (:org,:role,'workspace.create','organization')
        """), {"org": org, "role": prefix + "-role"})
        connection.execute(text("""
          INSERT INTO governance.assignments
          (organization_id,assignment_id,principal_id,principal_type,role_id,scope_type,version,status)
          VALUES (:org,:assignment,:actor,'human-user',:role,'organization',1,'active')
        """), {"org": org, "assignment": prefix + "-assignment", "actor": actor, "role": prefix + "-role"})
        step = "memory-projection-setup"
        memory = MemoryManagementTransaction(None, None)
        memory.state = SimpleNamespace(organization_members=memberships)
        memory.idtx = SimpleNamespace(principal=principals.get)
        scope = Scope("organization", OrganizationId(org))
        step = "runtime-role-switch"
        connection.exec_driver_sql("SET LOCAL ROLE eaag_s03_identity")
        query = text("SELECT organization.acc01_principal_discovery(:digest,:org,:search,:offset,:limit)")
        step = "positive-principal-projection"
        cases = 0
        for search in ("", "alpha", "فارسی", "_%", "does-not-exist", prefix + "-b"):
            for offset, limit in ((0, 25), (0, 1), (1, 1), (10000, 25)):
                page = Page(offset, limit, search)
                expected, total = memory.principal_candidates(scope, page)
                actual = connection.execute(query, {
                    "digest": digest, "org": org, "search": search, "offset": offset, "limit": limit,
                }).scalar_one()
                require(actual == {"items": list(expected), "total": total})
                cases += 1
        step = "timezone-catalogue"
        now = connection.exec_driver_sql("SELECT transaction_timestamp()").scalar_one()
        catalogue = timezone_dataset(now)
        available = set(connection.exec_driver_sql("SELECT name FROM pg_catalog.pg_timezone_names").scalars())
        require(set(TIMEZONE_IDS) <= available)
        step = "timezone-offset-parity"
        for instant in ("2026-01-15T00:00:00+00:00", "2026-07-15T00:00:00+00:00"):
            from datetime import datetime
            for item in timezone_dataset(datetime.fromisoformat(instant))["items"]:
                seconds = connection.execute(text("""
                  SELECT extract(epoch FROM (
                    timezone(:zone,CAST(:at AS timestamptz)) -
                    timezone('UTC',CAST(:at AS timestamptz))))::integer
                """), {"zone": item["id"], "at": instant}).scalar_one()
                require(seconds == item["offsetSeconds"])
        step = "negative-authorization"
        for parameters, expected_state in (
            ({"digest": digest, "org": other, "search": "", "offset": 0, "limit": 25}, "42501"),
            ({"digest": "0" * 64, "org": org, "search": "", "offset": 0, "limit": 25}, "42501"),
            ({"digest": digest, "org": org, "search": "", "offset": 0, "limit": 26}, "23514"),
        ):
            denied = connection.begin_nested()
            observed = None
            try:
                connection.execute(query, parameters)
            except Exception as error:
                observed = safe_sqlstate(error)
            finally:
                denied.rollback()
            require(observed == expected_state)
        # Existing Identity repository privileges are preserved. Organization
        # tables remain inaccessible and the new summary is owning-port-only.
        step = "direct-access-denial"
        for sql in (
            "SELECT principal_id FROM organization.organization_memberships",
            "SELECT * FROM identity.acc01_active_human_summary('synthetic')",
        ):
            denied = connection.begin_nested()
            observed = None
            try:
                connection.exec_driver_sql(sql)
            except Exception as error:
                observed = safe_sqlstate(error)
            finally:
                denied.rollback()
            require(observed == "42501")
        step = "revocation-parity"
        for mutation in (
            "UPDATE governance.assignments SET status='revoked',version=version+1 WHERE assignment_id=:key",
            "UPDATE organization.organization_memberships SET status='revoked',version=version+1 WHERE organization_id=:org AND principal_id=:actor",
            "UPDATE identity.sessions SET revoked=true WHERE digest=:digest",
        ):
            changed = connection.begin_nested()
            try:
                connection.exec_driver_sql("RESET ROLE")
                connection.execute(text(mutation), {
                    "key": prefix + "-assignment", "org": org, "actor": actor, "digest": digest,
                })
                connection.exec_driver_sql("SET LOCAL ROLE eaag_s03_identity")
                denied = connection.begin_nested()
                observed = None
                try:
                    connection.execute(query, {
                        "digest": digest, "org": org, "search": "", "offset": 0, "limit": 25,
                    })
                except Exception as error:
                    observed = safe_sqlstate(error)
                finally:
                    denied.rollback()
                require(observed == "42501")
            finally:
                changed.rollback()
        return {"principalCases": cases, "timezoneIdentifiers": len(catalogue["items"]),
                "timezoneOffsetInstants": 2, "denialCases": 8, "fixturesRolledBack": True}
    except Exception as error:
        state = safe_sqlstate(error)
        if not (
            isinstance(state, str)
            and len(state) == 5
            and state.isascii()
            and state.isalnum()
        ):
            state = "unknown"
        print(
            f"ACC-01-ORG R02 parity diagnostic; step={step}; sqlstate={state}",
            flush=True,
        )
        raise
    finally:
        savepoint.rollback()

"""User-only real PostgreSQL scenarios. Reuses named disposable coordination fixtures.

These fixtures truncate synthetic security tables, as does the historical regression suite.
No database connection occurs at import/discovery. Remediation execution is user-only.
"""

import json
import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from threading import Barrier

import test_coordinated_postgresql as fixtures
from eaag_application.context.service import ContextResolver, DenyDelegation
from eaag_application.identity.session_ports import SessionInputs
from eaag_application.organizations.ports import OrganizationScope
from eaag_domain.context import ScopeSelector
from eaag_domain.errors import AuthorizationDenied, ConcurrencyConflict, DependencyUnavailable
from eaag_domain.governance import Role, RoleAssignment, Scope
from eaag_domain.organizations import (
    MembershipStatus,
    Workspace,
    WorkspacePolicyCompatibility,
    WorkspaceSettings,
)
from eaag_domain.values import ConcurrencyVersion, OrganizationId, ResourceName, WorkspaceId
from eaag_persistence.configuration import MARKER, TestDatabase, verify_target
from eaag_persistence.context_read import ContextReadStore
from eaag_persistence.diagnostics import capture_test_failures
from eaag_persistence.unit_of_work import PostgresUnitOfWork
from slice051_diagnostics import exception_facts, expected_rejection, stage
from slice_fixtures import ALICE, BOB
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

ROOT = Path(__file__).resolve().parents[3]


@unittest.skipUnless(
    os.environ.get("EAAG_SLICE051_RUN_POSTGRESQL") == "1",
    "Explicit user PostgreSQL opt-in required",
)
class ContextPostgresTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fixtures.CoordinationPostgresTests.setUpClass()
        cls.addClassCleanup(fixtures.CoordinationPostgresTests.doClassCleanups)
        data = json.loads((ROOT / ".slice02-test/connections.json").read_text())
        cls.engine = TestDatabase(data["context"], MARKER, pool_size=1).engine()
        cls.addClassCleanup(cls.engine.dispose)
        verify_target(cls.engine, "eaag_s051_context")

    def setUp(self):
        self.fixture = fixtures.CoordinationPostgresTests()
        self.fixture._testMethodName = self._testMethodName
        from slice0726_fixture import require_legacy_fixture

        require_legacy_fixture(self.fixture.engines["migrator"], self._testMethodName)
        self.addCleanup(self.cleanup_fixture)
        with stage("fixture-initialization"):
            self.fixture.setUp()
            self.fixture.setup_coverage()
        self.bind_resolver(BOB)

    def bind_resolver(self, principal):
        now = datetime.now(UTC)
        self.fixture.clock = type("Clock", (), {"now": lambda _: now})()
        with stage("session-authentication"):
            issued = self.fixture.bootstrap_service().login(
                principal.principal_id, self.fixture.password
            )
        self.inputs = SessionInputs(self.fixture.tokens)
        self.proof = self.inputs.bind(issued.token)
        self.store = ContextReadStore(self.engine, self.inputs)
        self.resolver = ContextResolver(
            self.store, self.fixture.clock, self.fixture.tokens, DenyDelegation()
        )
        self.selector = ScopeSelector(self.fixture.scope)

    def cleanup_fixture(self):
        # Propagate borrowed fixture cleanup failures to this test's result, not a result=None
        # unittest outcome inside an otherwise unrun helper TestCase.doCleanups().
        with stage("fixture-teardown"):
            while self.fixture._cleanups:
                function, args, kwargs = self.fixture._cleanups.pop()
                function(*args, **kwargs)

    def test_session_logout_invalidates_context(self):
        old = self.resolve()
        issued = self.fixture.bootstrap_service().login(BOB.principal_id, self.fixture.password)
        proof = self.inputs.bind(issued.token)
        current = self.resolver.resolve(
            proof, self.selector, request_id="req", correlation_id="corr"
        )
        self.fixture.bootstrap_service().logout(issued.token)
        with self.assertRaises(AuthorizationDenied):
            self.resolver.revalidate(proof, current, self.selector)
        self.assertEqual(self.resolve().identity, old.identity)

    def resolve(self):
        with stage("context-resolution"):
            return self.resolver.resolve(
                self.proof,
                self.selector,
                request_id="request-test",
                correlation_id="correlation-test",
            )

    def workspace(self):
        f = self.fixture
        # workspace_id is a global PK. The existing per-run/per-method organization ID
        # is already globally unique; reuse its grammar, not a constant or trimmed ID.
        ws = WorkspaceId(f.org.value)
        with stage("workspace-setup"):
            with PostgresUnitOfWork(f.engines["runtime"], OrganizationScope(f.org)) as unit:
                owner = unit.organizations.get()
                self.assertIsNotNone(owner)
                self.assertEqual(owner.organization_id, f.org)
                settings = WorkspaceSettings()
                value = Workspace.create(
                    ws,
                    owner,
                    ResourceName("Synthetic"),
                    ALICE,
                    settings,
                    f.clock.now(),
                    WorkspacePolicyCompatibility(f.org, ws, owner.version, settings, True),
                )
                unit.workspaces.add(value)
                self.assertEqual(unit.workspaces.get(ws), replace(value, pending_events=()))
                unit.commit_persistence_for_test()
        scope = Scope("workspace", f.org, ws)
        f.allow("membership.add", scope=scope)
        with stage("workspace-membership-creation"):
            f.call(lambda service: service.add_workspace(ALICE, scope, BOB), scope)
        self.membership_state(scope, MembershipStatus.ACTIVE, MembershipStatus.ACTIVE, 1, 1)
        return scope

    def membership_state(
        self, scope, organization_status, workspace_status, org_version, ws_version
    ):
        with stage("membership-state-verification"):
            with self.fixture.store.begin(scope) as tx:
                org = tx.access.memberships.organization(BOB.principal_id)
                ws = tx.access.memberships.workspace(scope.workspace_id, BOB.principal_id)
                self.assertIsNotNone(org)
                self.assertIsNotNone(ws)
                self.assertEqual(
                    (org.status, org.version.value), (organization_status, org_version)
                )
                self.assertEqual((ws.status, ws.version.value), (workspace_status, ws_version))

    def resolve_workspace(self, scope):
        with stage("context-resolution"):
            result = self.resolver.resolve(
                self.proof, ScopeSelector(scope), request_id="req", correlation_id="corr"
            )
        self.assertEqual(result.scope, scope)
        self.assertEqual(result.identity.principal, BOB)
        return result

    def require_scoped_rejection(self, operation, *, resolution=False):
        try:
            with stage("context-resolution" if resolution else "context-revalidation"):
                operation()
        except AuthorizationDenied as error:
            facts = exception_facts(error)
            self.assertEqual(str(error), "Scoped context unavailable")
            self.assertEqual(facts["sqlstates"], [])
            self.assertTrue(
                any(frame["function"] == "membership_projection" for frame in facts["sourceFrames"])
            )
            expected_rejection()
        else:
            self.fail("Expected scoped eligibility rejection was not reached")

    def test_workspace_requires_explicit_current_membership(self):
        scope = self.workspace()
        context = self.resolve_workspace(scope)
        self.assertEqual(context.scope, scope)
        self.assertEqual(context.permissions, frozenset())
        self.assertNotIn("membership.manage", context.permissions)

    def test_revoked_organization_blocks_retained_workspace(self):
        scope = self.workspace()
        selector = ScopeSelector(scope)
        old = self.resolve_workspace(scope)
        with stage("membership-revocation"):
            self.mutate("membership")
        self.membership_state(scope, MembershipStatus.REVOKED, MembershipStatus.ACTIVE, 2, 1)
        self.require_scoped_rejection(lambda: self.resolver.revalidate(self.proof, old, selector))

    def test_workspace_membership_revocation_invalidates_context(self):
        scope = self.workspace()
        selector = ScopeSelector(scope)
        old = self.resolve_workspace(scope)
        f = self.fixture
        self.prepare_workspace_actor(scope)
        with stage("membership-revocation"):
            f.call(
                lambda service: service.revoke_membership(
                    ALICE, scope, BOB.principal_id, ConcurrencyVersion(1)
                ),
                scope,
            )
        self.membership_state(scope, MembershipStatus.ACTIVE, MembershipStatus.REVOKED, 1, 2)
        f.assert_coverage()
        self.require_scoped_rejection(lambda: self.resolver.revalidate(self.proof, old, selector))

    def prepare_workspace_actor(self, scope):
        """Independent fixture authority, not a PDP or permission inheritance rule."""
        f = self.fixture
        with stage("mutation-authority-verification"):
            authenticated = f.bootstrap_service().login(ALICE.principal_id, f.password)
            self.assertEqual(f.bootstrap_service().validate(authenticated.token).principal, ALICE)
            # The owner label/organization role never creates workspace membership implicitly.
            f.call(lambda service: service.add_workspace(ALICE, scope, ALICE), scope)
            permissions = frozenset({"workspace.manage"})
            role = Role(
                "workspace-actor",
                ResourceName("Synthetic"),
                scope,
                tuple(permissions),
                ConcurrencyVersion(1),
            )
            f.allow("role.create", permissions, scope)
            f.call(lambda service: service.create_role(ALICE, scope, role), scope)
            f.allow("role.assign", permissions, scope)
            assignment = RoleAssignment(
                "workspace-actor-assignment", ALICE, role.role_id, scope, ConcurrencyVersion(1)
            )
            f.call(lambda service: service.assign(ALICE, scope, assignment), scope)
            f.allow("rbac.resolve", scope=scope)
            self.assertEqual(f.service.resolve(ALICE, ALICE, scope).permissions, permissions)
            with f.store.begin(scope) as tx:
                self.assertTrue(tx.principal_eligibility(ALICE).active)
                self.assertTrue(tx.scope_eligibility(f.org, scope.workspace_id).active)
                self.assertEqual(
                    tx.access.memberships.organization(ALICE.principal_id).status,
                    MembershipStatus.ACTIVE,
                )
                self.assertEqual(
                    tx.access.memberships.workspace(scope.workspace_id, ALICE.principal_id).status,
                    MembershipStatus.ACTIVE,
                )
            # A role candidate above is NOT authority. Explicit exact-scope synthetic approval
            # is independently required by the existing isolated mutation contract.
            f.allow("membership.revoke", scope=scope)
            decision = f.authority.decide(ALICE, "membership.revoke", scope, frozenset())
            self.assertIs(decision.allowed, True)
            self.assertEqual(decision.obligations, ())
            f.assert_coverage()

    def test_workspace_revocation_audit_failure_rolls_back(self):
        scope = self.workspace()
        self.prepare_workspace_actor(scope)
        f = self.fixture
        f.authority.audit_available = False
        with self.assertRaises(DependencyUnavailable) as rejected:
            f.call(
                lambda service: service.revoke_membership(
                    ALICE, scope, BOB.principal_id, ConcurrencyVersion(1)
                ),
                scope,
            )
        self.assertEqual(str(rejected.exception), "Mandatory audit intent unavailable")
        self.membership_state(scope, MembershipStatus.ACTIVE, MembershipStatus.ACTIVE, 1, 1)
        f.assert_coverage()

    def test_workspace_revocation_requires_exact_authority(self):
        scope = self.workspace()
        self.prepare_workspace_actor(scope)
        f = self.fixture
        del f.authority.decisions[(ALICE, "membership.revoke", scope, frozenset())]
        with capture_test_failures() as events:
            with self.assertRaises(AuthorizationDenied) as rejected:
                f.call(
                    lambda service: service.revoke_membership(
                        ALICE, scope, BOB.principal_id, ConcurrencyVersion(1)
                    ),
                    scope,
                )
        self.assertEqual(str(rejected.exception), "Explicit current delegation authority required")
        self.assertEqual(events, [])
        self.membership_state(scope, MembershipStatus.ACTIVE, MembershipStatus.ACTIVE, 1, 1)
        f.assert_coverage()

    def workspace_race(self, kind):
        scope = self.workspace()
        self.prepare_workspace_actor(scope)
        f = self.fixture

        def revoke_workspace():
            f.call(
                lambda service: service.revoke_membership(
                    ALICE, scope, BOB.principal_id, ConcurrencyVersion(1)
                ),
                scope,
            )

        def other():
            self.mutate(kind)

        # Both legitimate operations must reach the final commit boundary independently.
        # Existing helper intercepts only finish and rolls back; no original assertion changes.
        f.assert_operation_can_reach_commit(revoke_workspace)
        f.assert_operation_can_reach_commit(other)
        barrier = Barrier(2, timeout=10)

        def run(operation):
            barrier.wait()
            with capture_test_failures() as events:
                try:
                    operation()
                    return "committed"
                except ConcurrencyConflict:
                    if not any(event["sqlstate"] in {"40001", "40P01"} for event in events):
                        raise
                    return "database-concurrency-conflict"
                except DBAPIError as error:
                    if error.orig.sqlstate not in {"40001", "40P01"}:
                        raise
                    return "database-concurrency-conflict"

        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(run, operation) for operation in (revoke_workspace, other)]
            results = [future.result(timeout=20) for future in futures]
        # Both commits are legitimate in a serial order; unrelated denials are not race losses.
        self.assertGreaterEqual(results.count("committed"), 1)
        with f.store.begin(scope) as tx:
            member = tx.access.memberships.workspace(scope.workspace_id, BOB.principal_id)
            committed = results[0] == "committed"
            self.assertEqual(
                member.status, MembershipStatus.REVOKED if committed else MembershipStatus.ACTIVE
            )
            self.assertEqual(member.version.value, 2 if committed else 1)
        committed = results[1] == "committed"
        if kind == "principal":
            self.assertEqual(f.status(BOB).value, "disabled" if committed else "active")
        else:
            with f.store.begin(f.scope) as tx:
                if kind == "membership":
                    value = tx.access.memberships.organization(BOB.principal_id)
                    self.assertEqual(
                        value.status,
                        MembershipStatus.REVOKED if committed else MembershipStatus.ACTIVE,
                    )
                    self.assertEqual(value.version.value, 2 if committed else 1)
                elif kind == "assignment":
                    value = tx.access.roles.assignment("assignment-b")
                    self.assertEqual(value.status, "revoked" if committed else "active")
                    self.assertEqual(value.version.value, 2 if committed else 1)
                else:
                    value = tx.access.roles.role("candidate-admin")
                    self.assertEqual(value.version.value, 2 if committed else 1)
        f.assert_coverage()

    def test_workspace_revocation_races_organization_revocation(self):
        self.workspace_race("membership")

    def test_workspace_revocation_races_principal_disablement(self):
        self.workspace_race("principal")

    def test_workspace_revocation_races_assignment_revocation(self):
        self.workspace_race("assignment")

    def test_workspace_revocation_races_role_change(self):
        self.workspace_race("role")

    def test_capability_acl_schema_and_nested_dependencies(self):
        self.resolve()
        functions = (
            "identity.context_session(text)",
            "organization.context_membership(text,text,text)",
            "governance.context_roles(text,text,text)",
        )
        with self.engine.connect() as connection:
            for name in functions:
                self.assertTrue(
                    connection.execute(
                        text("SELECT has_function_privilege(current_user,:name,'EXECUTE')"),
                        {"name": name},
                    ).scalar_one()
                )
                self.assertFalse(
                    connection.execute(
                        text(
                            "SELECT EXISTS(SELECT 1 FROM pg_proc p, "
                            "LATERAL aclexplode(coalesce(p.proacl,acldefault('f',p.proowner))) acl "
                            "WHERE p.oid=CAST(:name AS regprocedure) AND acl.grantee=0 "
                            "AND acl.privilege_type='EXECUTE')"
                        ),
                        {"name": name},
                    ).scalar_one()
                )
            for schema in ("identity", "organization", "governance", "public"):
                self.assertFalse(
                    connection.execute(
                        text("SELECT has_schema_privilege(current_user,:schema,'CREATE')"),
                        {"schema": schema},
                    ).scalar_one()
                )

    def test_foreign_workspace_ownership_and_unknown_workspace_deny(self):
        scope = self.workspace()
        self.resolve_workspace(scope)
        for bad in (
            Scope("workspace", OrganizationId("foreign-context"), scope.workspace_id),
            Scope("workspace", scope.organization_id, WorkspaceId("missing")),
        ):
            with self.subTest(scope=bad):
                self.require_scoped_rejection(
                    lambda bad=bad: self.resolver.resolve(
                        self.proof, ScopeSelector(bad), request_id="req", correlation_id="corr"
                    ),
                    resolution=True,
                )

    def mutate(self, kind):
        f = self.fixture
        if kind == "principal":
            f.service.disable(ALICE, BOB, ConcurrencyVersion(1))
        elif kind == "membership":
            f.allow("membership.revoke")
            f.call(
                lambda s: s.revoke_membership(
                    ALICE, f.scope, BOB.principal_id, ConcurrencyVersion(1)
                )
            )
        elif kind == "assignment":
            f.allow("role.revoke", frozenset({"membership.manage"}))
            f.call(
                lambda s: s.revoke_assignment(ALICE, f.scope, "assignment-b", ConcurrencyVersion(1))
            )
        elif kind == "role":
            permissions = frozenset({"membership.manage", "role.manage"})
            f.allow("role.change", permissions)
            f.call(
                lambda s: s.change_role(
                    ALICE,
                    f.scope,
                    "candidate-admin",
                    tuple(sorted(permissions)),
                    ConcurrencyVersion(1),
                )
            )
        else:
            raise AssertionError("Unknown test mutation")

    def test_authoritative_positive_and_read_only_snapshot(self):
        with self.fixture.engines["migrator"].connect() as connection:
            before = connection.execute(
                text("SELECT session_id,idle_expires_at FROM identity.sessions ORDER BY session_id")
            ).all()
        result = self.resolve()
        self.assertEqual(result.identity.principal, BOB)
        self.assertEqual(result.permissions, frozenset({"membership.manage"}))
        with self.store.begin() as snapshot:
            c = snapshot.active()
            self.assertEqual(
                c.execute(text("SHOW transaction_isolation")).scalar_one(), "repeatable read"
            )
            self.assertEqual(c.execute(text("SHOW transaction_read_only")).scalar_one(), "on")
        with self.fixture.engines["migrator"].connect() as connection:
            after = connection.execute(
                text("SELECT session_id,idle_expires_at FROM identity.sessions ORDER BY session_id")
            ).all()
        self.assertEqual(before, after)

    def test_revalidation_after_principal_disablement(self):
        old = self.resolve()
        self.mutate("principal")
        with self.assertRaises(AuthorizationDenied):
            self.resolver.revalidate(self.proof, old, self.selector)

    def test_revalidation_after_membership_revocation(self):
        old = self.resolve()
        self.mutate("membership")
        with self.assertRaises(AuthorizationDenied):
            self.resolver.revalidate(self.proof, old, self.selector)

    def test_revalidation_after_assignment_revocation(self):
        old = self.resolve()
        self.mutate("assignment")
        with self.assertRaises(ConcurrencyConflict):
            self.resolver.revalidate(self.proof, old, self.selector)
        self.assertEqual(self.resolve().permissions, frozenset())

    def test_revalidation_after_role_change(self):
        old = self.resolve()
        self.mutate("role")
        with self.assertRaises(ConcurrencyConflict):
            self.resolver.revalidate(self.proof, old, self.selector)
        self.assertEqual(
            self.resolve().permissions, frozenset({"membership.manage", "role.manage"})
        )

    def snapshot_schedule(self, kind):
        old = self.resolve()
        barrier = Barrier(2, timeout=10)

        def writer():
            barrier.wait()
            self.mutate(kind)
            barrier.wait()

        with ThreadPoolExecutor(max_workers=1) as pool:
            with self.store.begin() as snapshot:
                before = snapshot.authentication(self.proof)
                members = snapshot.membership(self.proof, self.fixture.scope)
                versions = (members.organization.version.value,)
                candidates = snapshot.candidates(
                    self.proof, self.fixture.scope, versions, old.resolved_at
                )
                future = pool.submit(writer)
                barrier.wait()
                barrier.wait()
                future.result(timeout=10)
                self.assertEqual(snapshot.authentication(self.proof), before)
                self.assertEqual(snapshot.membership(self.proof, self.fixture.scope), members)
                self.assertEqual(
                    snapshot.candidates(self.proof, self.fixture.scope, versions, old.resolved_at),
                    candidates,
                )
        expected = (
            AuthorizationDenied if kind in {"principal", "membership"} else ConcurrencyConflict
        )
        with self.assertRaises(expected):
            self.resolver.revalidate(self.proof, old, self.selector)

    def test_snapshot_principal_disablement(self):
        self.snapshot_schedule("principal")

    def test_snapshot_membership_revocation(self):
        self.snapshot_schedule("membership")

    def test_snapshot_assignment_revocation(self):
        self.snapshot_schedule("assignment")

    def test_snapshot_role_change(self):
        self.snapshot_schedule("role")

    def test_pool_reuse_after_foreign_selector_and_error(self):
        for _ in range(3):
            foreign = ScopeSelector(Scope("organization", OrganizationId("foreign-context")))
            with self.assertRaises(AuthorizationDenied):
                self.resolver.resolve(self.proof, foreign, request_id="req", correlation_id="corr")
            with self.assertRaises(DBAPIError):
                with self.store.begin() as snapshot:
                    snapshot.active().execute(text("SELECT 1/0"))
            self.assertEqual(self.resolve().scope, self.fixture.scope)
            with self.store.begin() as snapshot:
                self.assertFalse(
                    snapshot.active()
                    .execute(text("SELECT current_setting('eaag.organization_id',true)"))
                    .scalar_one()
                )

    def test_runtime_cannot_read_credentials_or_mutate_or_assume_owner(self):
        self.resolve()  # Positive control: missing nested privileges cannot count as success.
        for sql in (
            "SELECT * FROM identity.credentials",
            "SELECT * FROM identity.sessions",
            "SELECT * FROM organization.organizations",
            "SELECT * FROM governance.roles",
            "UPDATE identity.principals SET status='disabled'",
            "SET ROLE eaag_s051_identity_read",
            "CREATE TABLE public.context_escape(id integer)",
        ):
            with self.subTest(sql=sql), self.assertRaises(DBAPIError) as rejected:
                with self.engine.begin() as connection:
                    connection.execute(text(sql))
            self.assertEqual(rejected.exception.orig.sqlstate, "42501")

    def test_unrelated_roles_cannot_invoke_capabilities(self):
        for key in ("runtime", "access", "identity", "coordination"):
            with self.subTest(role=key), self.assertRaises(DBAPIError) as rejected:
                with self.fixture.engines[key].begin() as connection:
                    connection.execute(text("SELECT * FROM identity.context_session('invalid')"))
            self.assertEqual(rejected.exception.orig.sqlstate, "42501")

    def test_runtime_and_owners_have_no_superuser_or_bypassrls(self):
        with self.engine.connect() as connection:
            rows = connection.execute(
                text(
                    "SELECT rolname,rolsuper,rolbypassrls,rolcreatedb,rolcreaterole "
                    "FROM pg_roles WHERE rolname LIKE 'eaag_s051_%'"
                )
            ).all()
        self.assertEqual(len(rows), 4)
        for row in rows:
            self.assertFalse(any(row[1:]))

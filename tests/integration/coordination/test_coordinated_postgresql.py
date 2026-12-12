"""User-operated real PostgreSQL integration; no SQLite substitute or implicit opt-in."""

import json
import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier
from unittest.mock import patch

from eaag_application.coordination.service import ActualInitialGrant, Coordinator
from eaag_application.governance.ports import MutationDecision
from eaag_application.identity.service import LocalIdentityService, PasswordPolicy
from eaag_application.organizations.ports import OrganizationScope, PlatformScope
from eaag_application.testing.access import SyntheticAccessAuthority
from eaag_domain.errors import (
    AuthorizationDenied,
    ConcurrencyConflict,
    DependencyUnavailable,
    InvariantViolation,
)
from eaag_domain.governance import Role, RoleAssignment, Scope
from eaag_domain.identity import AccountStatus, Principal
from eaag_domain.values import ConcurrencyVersion, OrganizationId, ResourceName
from eaag_identity_adapters.security import Argon2Passwords, OpaqueTokens, SyntheticSecurity
from eaag_persistence.bootstrap import AtomicBootstrapStore, AtomicBootstrapTransaction
from eaag_persistence.configuration import MARKER, TestDatabase, verify_target
from eaag_persistence.coordination import CoordinatedPostgresTransaction, CoordinatedStore
from eaag_persistence.diagnostics import capture_test_failures
from eaag_persistence.identity import IdentityPostgresStore
from eaag_persistence.unit_of_work import PostgresUnitOfWork
from slice_fixtures import ALICE, AT, BOB, organization
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

ROOT = Path(__file__).resolve().parents[3]


class Audit:
    available = True

    def stage(self, tx, action, actor):
        if self.available is not True:
            return self.available
        tx.stage_audit(action, actor)
        return True


@unittest.skipUnless(
    os.environ.get("EAAG_SLICE041_RUN_POSTGRESQL") == "1",
    "Explicit user PostgreSQL opt-in required",
)
class CoordinationPostgresTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((ROOT / ".slice02-test/connections.json").read_text())
        cls.engines = {}
        for key, role in (
            ("coordination", "eaag_s041_coordination"),
            ("identity", "eaag_s03_identity"),
            ("migrator", "eaag_s02_migrator"),
            ("runtime", "eaag_s02_runtime"),
            ("access", "eaag_s04_access"),
            ("platform", "eaag_s02_platform"),
        ):
            engine = TestDatabase(cls.data[key], MARKER, pool_size=4).engine()
            verify_target(engine, role)
            cls.engines[key] = engine
            cls.addClassCleanup(engine.dispose)

    def setUp(self):
        from slice0726_fixture import require_legacy_fixture

        run = require_legacy_fixture(self.engines["migrator"], self._testMethodName)
        self.addCleanup(self.reset)
        self.reset()
        self.seed(run, ALICE, BOB)

    def seed(self, run, alice, bob):
        self.clock = type("Clock", (), {"now": lambda _: AT})()
        self.authority = SyntheticAccessAuthority(audit_available=True)
        self.authority.decisions[
            (alice, "identity.coordinated.disable", Scope("platform"), frozenset())
        ] = MutationDecision(True)
        self.audit = Audit()
        self.operator = SyntheticSecurity(operator_allowed=True, audit_available=True)
        self.store = CoordinatedStore(self.engines["coordination"])
        self.service = Coordinator(
            self.store, self.authority, self.authority, self.audit, self.operator, self.clock
        )
        self.identity = IdentityPostgresStore(self.engines["identity"])
        self.tokens = OpaqueTokens()
        self.password = self.tokens.new()
        self.hasher = Argon2Passwords()
        verifier = self.hasher.hash(self.password)
        for principal in (alice, bob):
            with self.identity.begin() as tx:
                tx.create_local(
                    Principal(
                        principal,
                        ResourceName("Synthetic"),
                        AccountStatus.ACTIVE,
                        ConcurrencyVersion(1),
                    ),
                    verifier,
                )
                tx.commit_isolated()
        suffix = run + "-" + self._testMethodName.replace("_", "-")
        self.org = OrganizationId(("coord-" + suffix)[:128])
        with PostgresUnitOfWork(
            self.engines["platform"], OrganizationScope(self.org), platform_scope=PlatformScope()
        ) as tx:
            tx.organizations.add(organization(self.org, alice))
            tx.commit_persistence_for_test()
        self.scope = Scope("organization", self.org)

    def reset(self):
        from slice0726_fixture import require_legacy_fixture

        require_legacy_fixture(self.engines["migrator"], self._testMethodName)
        with self.engines["migrator"].begin() as connection:
            connection.execute(
                text(
                    "TRUNCATE governance.initial_platform_assignments,"
                    "governance.assignments,governance.role_permissions,governance.roles,"
                    "governance.administrative_coverage,organization.workspace_memberships,"
                    "organization.organization_memberships,identity.sessions,identity.credentials,"
                    "identity.external_bindings,identity.capabilities,identity.throttles,"
                    "identity.installation,identity.principals,s03_test.authentication_evidence,"
                    "s03_test.initial_grant_evidence,s041_test.audit_intents"
                )
            )
            connection.execute(text("INSERT INTO identity.installation(singleton) VALUES(true)"))

    def allow(self, action, permissions=frozenset(), scope=None, *, actor=ALICE):
        self.authority.decisions[(actor, action, scope or self.scope, permissions)] = (
            MutationDecision(True, permissions)
        )

    def call(self, operation, scope=None):
        return self.service.access(scope or self.scope, operation)

    def setup_coverage(self, scope=None, *, alice=ALICE, bob=BOB):
        scope = scope or self.scope
        self.allow("membership.add", scope=scope, actor=alice)
        for p in (alice, bob):
            self.call(lambda service, p=p: service.add_organization(alice, scope, p), scope)
        permissions = frozenset({"membership.manage"})
        self.allow("role.create", permissions, scope, actor=alice)
        role = Role(
            "candidate-admin",
            ResourceName("Synthetic"),
            scope,
            tuple(permissions),
            ConcurrencyVersion(1),
        )
        self.call(lambda service: service.create_role(alice, scope, role), scope)
        self.allow("role.assign", permissions, scope, actor=alice)
        for p, name in ((alice, "assignment-a"), (bob, "assignment-b")):
            assignment = RoleAssignment(name, p, role.role_id, scope, ConcurrencyVersion(1))
            self.call(
                lambda service, assignment=assignment: service.assign(alice, scope, assignment),
                scope,
            )
        self.allow("administration.enroll", permissions, scope, actor=alice)
        self.call(lambda service: service.enroll_continuity(alice, scope, permissions), scope)

    def status(self, principal):
        with self.identity.begin() as tx:
            return tx.principal(principal.principal_id).status

    def assert_coverage(self, scope=None):
        scope = scope or self.scope
        self.allow("rbac.resolve", scope=scope)
        covered = False
        # Inspect as a separate current authoritative transaction, not old in-memory values.
        with self.store.begin(scope) as tx:
            for principal in (ALICE, BOB):
                fact = tx.principal_eligibility(principal)
                membership = tx.access.memberships.organization(principal.principal_id)
                if fact and fact.active and membership and membership.status.value == "active":
                    for assignment in tx.access.roles.assignments(principal.principal_id):
                        role = tx.access.roles.role(assignment.role_id)
                        if (
                            assignment.status == "active"
                            and role
                            and "membership.manage" in role.permissions
                        ):
                            covered = True
        self.assertTrue(covered)

    def assert_operation_can_reach_commit(self, operation):
        class ProbeRollback(Exception):
            pass

        # Exercise the actual authorized operation and all mandatory participants; only
        # intercept final commit so each competing operation starts from the same fixture.
        with (
            patch.object(CoordinatedPostgresTransaction, "finish", side_effect=ProbeRollback),
            self.assertRaises(ProbeRollback),
        ):
            operation()
        self.assertEqual(self.status(BOB), AccountStatus.ACTIVE)

    def race(self, first, second, *, probe=False, allowed_denials=frozenset()):
        if probe:
            self.assert_operation_can_reach_commit(first)
            self.assert_operation_can_reach_commit(second)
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
                except InvariantViolation as error:
                    if str(
                        error
                    ) != "Last effective administrative coverage cannot be removed" and not any(
                        event["stage"] == "administrator-continuity" for event in events
                    ):
                        raise
                    return "administrator-continuity-denied"
                except AuthorizationDenied as error:
                    if str(error) not in allowed_denials:
                        raise
                    return "explicit-eligibility-or-bootstrap-denial"
                except DBAPIError as error:
                    if error.orig.sqlstate == "40001":
                        return "serialization-conflict"
                    raise

        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(run, operation) for operation in (first, second)]
            results = [future.result(timeout=20) for future in futures]
        self.assertLessEqual(results.count("committed"), 1, results)
        self.assertGreaterEqual(results.count("committed"), 1, results)

    def test_authoritative_projection_and_unknown_identity(self):
        with self.store.begin(self.scope) as tx:
            fact = tx.principal_eligibility(ALICE)
            self.assertTrue(fact.active)
            self.assertEqual(set(fact.__dataclass_fields__), {"principal", "status", "version"})
            self.assertTrue(tx.scope_eligibility(self.org).active)
            with self.assertRaises(AuthorizationDenied):
                tx.scope_eligibility(OrganizationId("foreign"))

    def test_disable_and_last_administrator_protection(self):
        self.setup_coverage()
        self.service.disable(ALICE, BOB, ConcurrencyVersion(1))
        self.assertEqual(self.status(BOB), AccountStatus.DISABLED)
        with self.assertRaises(InvariantViolation):
            self.service.disable(ALICE, ALICE, ConcurrencyVersion(1))
        self.assertEqual(self.status(ALICE), AccountStatus.ACTIVE)
        self.assert_coverage()

    def test_identifier_check_dependency_is_granted_only_to_capability_owner(self):
        # Catalog facts are read as the actual restricted coordination login, not owner.
        with self.engines["coordination"].connect() as connection:
            self.assertTrue(
                connection.execute(
                    text(
                        "SELECT has_function_privilege("
                        "'eaag_s041_identity_cap','organization.valid_identifier(text)','EXECUTE')"
                    )
                ).scalar_one()
            )
            self.assertEqual(
                connection.execute(
                    text(
                        "SELECT pg_get_userbyid(proowner) "
                        "FROM pg_proc WHERE "
                        "oid='identity.disable_coordinated(text,text,bigint)'::regprocedure"
                    )
                ).scalar_one(),
                "eaag_s041_identity_cap",
            )
        self.setup_coverage()
        self.service.disable(ALICE, BOB, ConcurrencyVersion(1))
        self.assertEqual(self.status(BOB), AccountStatus.DISABLED)
        self.assert_coverage()

    def test_ordinary_roles_cannot_invoke_coordinated_disablement(self):
        for key in ("runtime", "access", "identity"):
            with self.subTest(role=key), self.assertRaises(DBAPIError) as rejected:
                with self.engines[key].begin() as connection:
                    connection.execute(
                        text("SELECT identity.disable_coordinated(:id,:type,1)"),
                        {"id": BOB.principal_id, "type": BOB.principal_type.value},
                    )
            self.assertEqual(rejected.exception.orig.sqlstate, "42501")
        self.assertEqual(self.status(BOB), AccountStatus.ACTIVE)

    def test_missing_authority_and_stale_version_leave_identity_unchanged(self):
        self.setup_coverage()
        with self.assertRaises(ConcurrencyConflict):
            self.service.disable(ALICE, BOB, ConcurrencyVersion(2))
        self.authority.decisions.clear()
        with self.assertRaises(AuthorizationDenied):
            self.service.disable(ALICE, BOB, ConcurrencyVersion(1))
        self.assertEqual(self.status(BOB), AccountStatus.ACTIVE)

    def test_a_disable_races_assignment_revocation(self):
        self.setup_coverage()
        self.allow("role.revoke", frozenset({"membership.manage"}))
        self.race(
            lambda: self.service.disable(ALICE, BOB, ConcurrencyVersion(1)),
            lambda: self.call(
                lambda s: s.revoke_assignment(
                    ALICE, self.scope, "assignment-a", ConcurrencyVersion(1)
                )
            ),
            probe=True,
        )
        self.assert_coverage()

    def test_b_disable_races_membership_revocation(self):
        self.setup_coverage()
        self.allow("membership.revoke")
        self.race(
            lambda: self.service.disable(ALICE, BOB, ConcurrencyVersion(1)),
            lambda: self.call(
                lambda s: s.revoke_membership(
                    ALICE, self.scope, ALICE.principal_id, ConcurrencyVersion(1)
                )
            ),
            probe=True,
        )
        self.assert_coverage()

    def test_c_disable_races_role_change(self):
        self.setup_coverage()
        self.assert_operation_can_reach_commit(
            lambda: self.service.disable(ALICE, BOB, ConcurrencyVersion(1))
        )
        self.allow("role.change", frozenset({"role.manage"}))
        # Removing the shared required permission must deny independently of the race.
        barrier = Barrier(2, timeout=10)

        def disable():
            barrier.wait()
            self.service.disable(ALICE, BOB, ConcurrencyVersion(1))

        def change():
            barrier.wait()
            with capture_test_failures() as events:
                try:
                    self.call(
                        lambda s: s.change_role(
                            ALICE,
                            self.scope,
                            "candidate-admin",
                            ("role.manage",),
                            ConcurrencyVersion(1),
                        )
                    )
                except InvariantViolation as error:
                    self.assertEqual(
                        str(error), "Last effective administrative coverage cannot be removed"
                    )
                except ConcurrencyConflict:
                    self.assertTrue(
                        any(event["sqlstate"] in {"40001", "40P01"} for event in events)
                    )
                else:
                    self.fail("Removing shared required coverage must not commit")

        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(disable), pool.submit(change)]
            for future in futures:
                future.result(timeout=20)
        self.assert_coverage()

    def test_multi_organization_rejection_is_atomic(self):
        self.setup_coverage()
        other = OrganizationId(self.org.value[:110] + "-other")
        with PostgresUnitOfWork(
            self.engines["platform"], OrganizationScope(other), platform_scope=PlatformScope()
        ) as tx:
            tx.organizations.add(organization(other))
            tx.commit_persistence_for_test()
        foreign = Scope("organization", other)
        self.setup_coverage(foreign)
        self.allow("membership.revoke", scope=foreign)
        self.call(
            lambda s: s.revoke_membership(
                ALICE, foreign, ALICE.principal_id, ConcurrencyVersion(1)
            ),
            foreign,
        )
        with self.assertRaises(InvariantViolation):
            self.service.disable(ALICE, BOB, ConcurrencyVersion(1))
        self.assertEqual(self.status(BOB), AccountStatus.ACTIVE)
        self.assert_coverage(self.scope)
        self.assert_coverage(foreign)

    def test_audit_failure_rolls_back_identity(self):
        self.setup_coverage()
        issued = self.bootstrap_service().login(BOB.principal_id, self.password)
        digest = self.tokens.digest(issued.token)
        reached = []

        def fail_at_audit(tx, action, actor):
            self.assertFalse(tx.principal_eligibility(BOB).active)
            reached.append(action)
            return False

        with patch.object(self.audit, "stage", side_effect=fail_at_audit):
            with self.assertRaises(DependencyUnavailable):
                self.service.disable(ALICE, BOB, ConcurrencyVersion(1))
        self.assertEqual(reached, ["identity.coordinated.disable"])
        self.assertEqual(self.status(BOB), AccountStatus.ACTIVE)
        with self.identity.begin() as tx:
            self.assertFalse(tx.session(digest).revoked)
        self.service.disable(ALICE, BOB, ConcurrencyVersion(1))
        with self.identity.begin() as tx:
            self.assertTrue(tx.session(digest).revoked)

    def test_d_multi_organization_disable_races_revocation(self):
        self.setup_coverage()
        other = OrganizationId(self.org.value[:110] + "-second")
        with PostgresUnitOfWork(
            self.engines["platform"], OrganizationScope(other), platform_scope=PlatformScope()
        ) as tx:
            tx.organizations.add(organization(other))
            tx.commit_persistence_for_test()
        second = Scope("organization", other)
        self.setup_coverage(second)
        self.allow("membership.revoke", scope=second)
        self.race(
            lambda: self.service.disable(ALICE, BOB, ConcurrencyVersion(1)),
            lambda: self.call(
                lambda s: s.revoke_membership(
                    ALICE, second, ALICE.principal_id, ConcurrencyVersion(1)
                ),
                second,
            ),
            probe=True,
        )
        self.assert_coverage(self.scope)
        self.assert_coverage(second)

    def test_e_membership_and_enrollment_discovery_phantom(self):
        self.setup_coverage()
        other = OrganizationId(self.org.value[:110] + "-new")
        with PostgresUnitOfWork(
            self.engines["platform"], OrganizationScope(other), platform_scope=PlatformScope()
        ) as tx:
            tx.organizations.add(organization(other))
            tx.commit_persistence_for_test()
        second = Scope("organization", other)
        permissions = frozenset({"membership.manage"})
        for action in ("role.create", "role.assign", "administration.enroll"):
            self.allow(action, permissions, second)
        self.allow("membership.add", scope=second)
        role = Role(
            "candidate-new",
            ResourceName("Synthetic"),
            second,
            ("membership.manage",),
            ConcurrencyVersion(1),
        )
        assignment = RoleAssignment("new-admin", BOB, role.role_id, second, ConcurrencyVersion(1))

        def enroll(s):
            s.add_organization(ALICE, second, BOB)
            s.create_role(ALICE, second, role)
            s.assign(ALICE, second, assignment)
            s.enroll_continuity(ALICE, second, permissions)

        self.race(
            lambda: self.service.disable(ALICE, BOB, ConcurrencyVersion(1)),
            lambda: self.call(enroll, second),
            probe=True,
            allowed_denials=frozenset({"Scoped identity unavailable"}),
        )
        self.assert_coverage(self.scope)
        with self.store.begin(second) as tx:
            enrolled = bool(tx.access.required_coverage())
        if enrolled:
            self.assertEqual(self.status(BOB), AccountStatus.ACTIVE)
            self.assert_coverage(second)

    def test_legacy_identity_path_cannot_disable_managed_subject(self):
        self.setup_coverage()
        with self.assertRaises(AuthorizationDenied), self.identity.begin() as tx:
            tx.disable(tx.principal(BOB.principal_id).disable(ConcurrencyVersion(1)))
            tx.commit_isolated()
        self.assertEqual(self.status(BOB), AccountStatus.ACTIVE)

    def test_database_privilege_separation(self):
        for key, sql in (
            ("coordination", "SELECT * FROM identity.credentials"),
            ("coordination", "SELECT * FROM identity.sessions"),
            ("coordination", "SELECT * FROM governance.initial_platform_assignments"),
            ("access", "SELECT * FROM identity.principals"),
            ("runtime", "SELECT * FROM governance.platform_roles"),
            ("coordination", "SET ROLE eaag_s02_owner"),
            ("coordination", "ALTER TABLE governance.roles DISABLE ROW LEVEL SECURITY"),
        ):
            with (
                self.subTest(key=key, sql=sql),
                self.assertRaises(DBAPIError),
                self.engines[key].begin() as connection,
            ):
                connection.execute(text(sql))

    def bootstrap_service(self):
        return LocalIdentityService(
            AtomicBootstrapStore(self.engines["identity"]),
            self.hasher,
            self.tokens,
            self.clock,
            self.operator,
            self.operator,
            ActualInitialGrant(self.operator),
            PasswordPolicy(frozenset({"password"})),
        )

    def test_actual_bootstrap_and_replay(self):
        service = self.bootstrap_service()
        capability = service.arm("bootstrap")
        service.bootstrap(
            capability, "initial-coordinated", ResourceName("Synthetic"), self.password
        )
        with self.engines["migrator"].connect() as connection:
            row = connection.execute(
                text("SELECT principal_id,scope_type FROM governance.initial_platform_assignments")
            ).one()
            self.assertEqual(tuple(row), ("initial-coordinated", "platform"))
        with self.assertRaises(AuthorizationDenied):
            self.bootstrap_service().bootstrap(
                capability, "replay", ResourceName("Synthetic"), self.password
            )

    def test_bootstrap_late_failure_rolls_back_all_participants(self):
        service = self.bootstrap_service()
        capability = service.arm("bootstrap")
        with patch.object(
            AtomicBootstrapTransaction,
            "complete_bootstrap",
            side_effect=InvariantViolation("fixture failure"),
        ):
            with self.assertRaises(InvariantViolation):
                service.bootstrap(
                    capability, "rollback-initial", ResourceName("Synthetic"), self.password
                )
        with self.engines["migrator"].connect() as connection:
            self.assertEqual(
                connection.execute(
                    text(
                        "SELECT count(*) FROM identity.principals "
                        "WHERE principal_id='rollback-initial'"
                    )
                ).scalar_one(),
                0,
            )
            self.assertEqual(
                connection.execute(
                    text("SELECT count(*) FROM governance.initial_platform_assignments")
                ).scalar_one(),
                0,
            )
            self.assertFalse(
                connection.execute(
                    text("SELECT initialized FROM identity.installation")
                ).scalar_one()
            )
        service.bootstrap(capability, "rollback-initial", ResourceName("Synthetic"), self.password)

    def test_concurrent_bootstrap_actual_grant_exactly_once(self):
        service = self.bootstrap_service()
        capability = service.arm("bootstrap")
        self.race(
            lambda: self.bootstrap_service().bootstrap(
                capability, "initial-one", ResourceName("Synthetic"), self.password
            ),
            lambda: self.bootstrap_service().bootstrap(
                capability, "initial-two", ResourceName("Synthetic"), self.password
            ),
            allowed_denials=frozenset({"Bootstrap unavailable"}),
        )
        with self.engines["migrator"].connect() as connection:
            self.assertEqual(
                connection.execute(
                    text("SELECT count(*) FROM governance.initial_platform_assignments")
                ).scalar_one(),
                1,
            )

    def test_membership_audit_failure_has_no_committed_record(self):
        self.allow("membership.add")
        for value in (False, None, 1):
            with patch.object(self.authority, "stage", return_value=value):
                with self.assertRaises(DependencyUnavailable):
                    self.call(lambda s: s.add_organization(ALICE, self.scope, BOB))
            with self.store.begin(self.scope) as tx:
                self.assertIsNone(tx.access.memberships.organization(BOB.principal_id))

    def test_bootstrap_participant_failure_matrix(self):
        service = self.bootstrap_service()
        capability = service.arm("bootstrap")
        for method in (
            "create_local",
            "stage_initial_platform_grant",
            "complete_bootstrap",
            "consume",
        ):
            with (
                self.subTest(method=method),
                patch.object(
                    AtomicBootstrapTransaction,
                    method,
                    side_effect=InvariantViolation("injected participant failure"),
                ),
            ):
                with self.assertRaises(InvariantViolation):
                    service.bootstrap(
                        capability, "matrix-initial", ResourceName("Synthetic"), self.password
                    )
            with self.engines["migrator"].connect() as connection:
                self.assertEqual(
                    connection.execute(
                        text(
                            "SELECT count(*) FROM identity.principals "
                            "WHERE principal_id='matrix-initial'"
                        )
                    ).scalar_one(),
                    0,
                )
                self.assertEqual(
                    connection.execute(
                        text(
                            "SELECT count(*) FROM identity.credentials "
                            "WHERE principal_id='matrix-initial'"
                        )
                    ).scalar_one(),
                    0,
                )
                self.assertEqual(
                    connection.execute(
                        text("SELECT count(*) FROM governance.initial_platform_assignments")
                    ).scalar_one(),
                    0,
                )
                self.assertFalse(
                    connection.execute(
                        text("SELECT initialized FROM identity.installation")
                    ).scalar_one()
                )
        service.bootstrap(capability, "matrix-initial", ResourceName("Synthetic"), self.password)

    def test_initial_platform_principal_cannot_be_disabled(self):
        service = self.bootstrap_service()
        capability = service.arm("bootstrap")
        result = service.bootstrap(
            capability, "initial-protected", ResourceName("Synthetic"), self.password
        )
        with self.assertRaises(InvariantViolation):
            self.service.disable(ALICE, result.reference, ConcurrencyVersion(1))
        self.assertEqual(self.status(result.reference), AccountStatus.ACTIVE)

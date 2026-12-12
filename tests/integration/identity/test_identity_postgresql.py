"""Synthetic real-PostgreSQL security tests. Destructive reset is identity-test-only."""

import json
import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch

from eaag_application.identity.service import LocalIdentityService, PasswordPolicy
from eaag_domain.errors import AuthorizationDenied, ConcurrencyConflict, DependencyUnavailable
from eaag_domain.identity import AccountStatus, ExternalIdentityReference, Principal, SecretText
from eaag_domain.values import ConcurrencyVersion, PrincipalReference, PrincipalType, ResourceName
from eaag_identity_adapters.security import (
    Argon2Passwords,
    OpaqueTokens,
    SyntheticAdministratorGrant,
    SyntheticSecurity,
)
from eaag_persistence.configuration import MARKER, TestDatabase, verify_target
from eaag_persistence.identity import IdentityPostgresStore, IdentityPostgresTransaction
from slice_fixtures import AT
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

ROOT = Path(__file__).resolve().parents[3]


@dataclass
class Clock:
    value: object = AT

    def now(self):
        return self.value


@unittest.skipUnless(
    os.environ.get("EAAG_SLICE03_RUN_POSTGRESQL") == "1",
    "Identity PostgreSQL requires explicit test opt-in",
)
class IdentityPostgresTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        data = json.loads((ROOT / ".slice02-test/connections.json").read_text())
        cls.engine = TestDatabase(data["identity"], MARKER, pool_size=4).engine()
        cls.migrator = TestDatabase(data["migrator"], MARKER).engine()
        cls.tenant = TestDatabase(data["runtime"], MARKER).engine()
        for engine, role in (
            (cls.engine, "eaag_s03_identity"),
            (cls.migrator, "eaag_s02_migrator"),
            (cls.tenant, "eaag_s02_runtime"),
        ):
            verify_target(engine, role)
            cls.addClassCleanup(engine.dispose)
        cls.passwords = Argon2Passwords()

    def setUp(self):
        from slice0726_fixture import require_legacy_fixture

        require_legacy_fixture(self.migrator, self._testMethodName)
        # Explicit opted-in disposable environment, owned named identity/test tables only.
        # No Organization/Workspace data or migration history is reset.
        with self.migrator.begin() as connection:
            connection.execute(
                text(
                    "TRUNCATE identity.sessions,identity.credentials,identity.external_bindings,"
                    "identity.capabilities,identity.throttles,identity.installation,identity.principals,"
                    "s03_test.authentication_evidence,s03_test.initial_grant_evidence,"
                    "governance.initial_platform_assignments "
                    "RESTART IDENTITY"
                )
            )
            connection.execute(text("INSERT INTO identity.installation(singleton) VALUES(true)"))
        self.store = IdentityPostgresStore(self.engine)
        self.security = SyntheticSecurity(operator_allowed=True, audit_available=True)
        self.grants = SyntheticAdministratorGrant(True)
        self.clock = Clock()
        self.tokens = OpaqueTokens()
        self.password = self.tokens.new()
        self.principal = Principal(
            PrincipalReference("identity-a", PrincipalType.HUMAN_USER),
            ResourceName("Synthetic"),
            AccountStatus.ACTIVE,
            ConcurrencyVersion(1),
        )
        self.service = self.make_service()

    def make_service(self):
        return LocalIdentityService(
            self.store,
            self.passwords,
            self.tokens,
            self.clock,
            self.security,
            self.security,
            self.grants,
            PasswordPolicy(frozenset({"password"})),
        )

    def create(self):
        self.service.create_local(self.principal, self.password)

    def login(self):
        return self.service.login(self.principal.reference.principal_id, self.password)

    def count(self, table):
        # Test-only fixed allowlist prevents interpolation of arbitrary identifiers.
        if table not in {"principals", "credentials", "sessions", "capabilities"}:
            raise ValueError("Invalid fixture table")
        with self.migrator.connect() as connection:
            return connection.execute(text("SELECT count(*) FROM identity." + table)).scalar_one()

    def test_create_login_validate_and_restart(self):
        self.create()
        issued = self.login()
        identity = self.make_service().validate(issued.token)
        self.assertEqual(identity.principal, self.principal.reference)
        self.assertFalse(hasattr(identity, "roles"))
        self.assertFalse(hasattr(identity, "organization_id"))

    def test_sessions_rotate_and_installation_cannot_be_reopened(self):
        token = self.service.arm("bootstrap")
        self.service.bootstrap(token, "initial", ResourceName("Synthetic"), self.password)
        first = self.service.login("initial", self.password)
        second = self.service.login("initial", self.password)
        self.assertFalse(first.token.value == second.token.value)
        self.assertNotEqual(
            first.identity.authentication.session_id, second.identity.authentication.session_id
        )
        with self.assertRaises(DBAPIError), self.engine.begin() as connection:
            connection.execute(
                text("UPDATE identity.installation SET initialized=false,principal_id=NULL")
            )

    def test_unknown_wrong_disabled_and_revoked_have_uniform_error(self):
        self.create()
        messages = []
        for account, password in (("unknown", self.password), ("identity-a", self.tokens.new())):
            with self.assertRaises(AuthorizationDenied) as failure:
                self.service.login(account, password)
            messages.append(str(failure.exception))
        self.service.disable("identity-a")
        with self.assertRaises(AuthorizationDenied) as failure:
            self.login()
        messages.append(str(failure.exception))
        self.assertEqual(len(set(messages)), 1)

    def test_raw_material_not_persisted(self):
        self.create()
        issued = self.login()
        bootstrap = self.service.arm("bootstrap")
        recovery = self.service.arm("recovery", "identity-a")
        with self.migrator.connect() as connection:
            for table, field in (
                ("credentials", "verifier"),
                ("sessions", "digest"),
                ("capabilities", "digest"),
            ):
                values = (
                    connection.execute(text(f"SELECT {field} FROM identity.{table}"))
                    .scalars()
                    .all()
                )
                for value in (self.password, issued.token, bootstrap, recovery):
                    self.assertFalse(any(value.value in stored for stored in values))

    def test_logout_and_account_disable_revoke(self):
        self.create()
        issued = self.login()
        self.service.logout(issued.token)
        with self.assertRaises(AuthorizationDenied):
            self.service.validate(issued.token)
        issued = self.login()
        self.service.disable("identity-a")
        with self.assertRaises(AuthorizationDenied):
            self.service.validate(issued.token)

    def test_expiry_boundary_idle_and_absolute(self):
        self.create()
        issued = self.login()
        self.clock.value = AT + timedelta(minutes=15)
        with self.assertRaises(AuthorizationDenied):
            self.service.validate(issued.token)
        self.clock.value = AT
        issued = self.login()
        for minute in (10, 20, 30, 40, 50):
            self.clock.value = AT + timedelta(minutes=minute)
            self.service.validate(issued.token)
        self.clock.value = AT + timedelta(hours=1)
        with self.assertRaises(AuthorizationDenied):
            self.service.validate(issued.token)

    def test_password_change_revokes_all_sessions(self):
        self.create()
        first, second = self.login(), self.login()
        new = self.tokens.new()
        self.service.change_password(first.token, self.password, new)
        for token in (first.token, second.token):
            with self.assertRaises(AuthorizationDenied):
                self.service.validate(token)
        self.password = new
        self.service.validate(self.login().token)

    def test_throttle_persists_and_recovers(self):
        self.create()
        for _ in range(5):
            with self.assertRaises(AuthorizationDenied):
                self.service.login("identity-a", self.tokens.new())
        with self.assertRaises(AuthorizationDenied):
            self.login()
        self.clock.value = AT + timedelta(seconds=60)
        self.make_service().validate(self.login().token)

    def test_concurrent_failed_attempts_do_not_issue_sessions(self):
        self.create()

        def attempt(_):
            try:
                self.service.login("identity-a", self.tokens.new())
                return True
            except (AuthorizationDenied, DependencyUnavailable):
                return False

        with ThreadPoolExecutor(max_workers=6) as pool:
            self.assertFalse(any(pool.map(attempt, range(6))))
        self.assertEqual(self.count("sessions"), 0)
        with self.store.begin() as tx:
            self.assertEqual(
                tx.run(
                    "SELECT attempts FROM identity.throttles WHERE bucket='account:identity-a'"
                ).scalar_one(),
                5,
            )

    def test_unknown_accounts_and_missing_origin_use_global_bucket(self):
        with self.store.begin() as tx:
            tx.reserve("global", AT, 60, 1)
            tx.run("UPDATE identity.throttles SET attempts=100 WHERE bucket='global'")
            tx.commit_isolated()
        with patch.object(
            self.passwords, "verify", side_effect=AssertionError("Hash should not run")
        ):
            for account in ("unknown-a", "unknown-b"):
                with self.assertRaises(AuthorizationDenied):
                    self.service.login(account, self.password)

    def test_origin_bucket_bounds_changing_accounts(self):
        for index in range(20):
            with self.assertRaises(AuthorizationDenied):
                self.service.login(
                    "unknown-" + str(index), self.password, trusted_origin="trusted-origin"
                )
        with patch.object(
            self.passwords, "verify", side_effect=AssertionError("Hash should not run")
        ):
            with self.assertRaises(AuthorizationDenied):
                self.service.login("new-account", self.password, trusted_origin="trusted-origin")

    def test_audit_failure_or_malformed_success_prevents_effects(self):
        self.security.audit_available = False
        with self.assertRaises(DependencyUnavailable):
            self.create()
        self.assertEqual(self.count("principals"), 0)
        with patch.object(self.security, "stage", return_value=1):
            with self.assertRaises(DependencyUnavailable):
                self.create()
        self.assertEqual(self.count("principals"), 0)

    def test_operator_and_production_boundaries(self):
        from eaag_control_plane.identity_test import compose_identity_test

        self.security.operator_allowed = False
        with self.assertRaises(AuthorizationDenied):
            self.service.arm("bootstrap")
        for mode in ("production", "", None):
            with self.assertRaises(AuthorizationDenied):
                compose_identity_test(
                    mode=mode,
                    database=TestDatabase("invalid"),
                    clock=self.clock,
                    security=self.security,
                    grants=self.grants,
                    policy=self.service.policy,
                )

    def test_bootstrap_success_replay_restart_and_rearm_denied(self):
        token = self.service.arm("bootstrap")
        self.service.bootstrap(token, "initial-admin", ResourceName("Synthetic"), self.password)
        with self.assertRaises(AuthorizationDenied):
            self.make_service().bootstrap(
                token, "second-admin", ResourceName("Synthetic"), self.password
            )
        with self.assertRaises(AuthorizationDenied):
            self.make_service().arm("bootstrap")
        self.assertEqual(self.count("principals"), 1)

    def test_bootstrap_concurrency_exactly_one_success(self):
        token = self.service.arm("bootstrap")

        def redeem(index):
            try:
                self.service.bootstrap(
                    token, "initial-" + str(index), ResourceName("Synthetic"), self.password
                )
                return True
            except AuthorizationDenied:
                return False

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sum(pool.map(redeem, range(2))), 1)
        self.assertEqual(self.count("principals"), 1)

    def test_bootstrap_expired_revoked_and_invalid(self):
        expired = self.service.arm("bootstrap")
        self.clock.value = AT + timedelta(minutes=10)
        with self.assertRaises(AuthorizationDenied):
            self.service.bootstrap(expired, "initial", ResourceName("Synthetic"), self.password)
        self.clock.value = AT
        revoked = self.service.arm("bootstrap")
        self.service.cancel("bootstrap", revoked)
        for token in (revoked, self.tokens.new()):
            with self.assertRaises(AuthorizationDenied):
                self.service.bootstrap(token, "initial", ResourceName("Synthetic"), self.password)
        self.assertEqual(self.count("principals"), 0)

    def test_bootstrap_grant_and_audit_failure_roll_back_consumption(self):
        token = self.service.arm("bootstrap")
        self.grants.available = False
        with self.assertRaises(DependencyUnavailable):
            self.service.bootstrap(token, "initial", ResourceName("Synthetic"), self.password)
        self.assertEqual(self.count("credentials"), 0)
        self.grants.available = True
        self.security.audit_available = False
        with self.assertRaises(DependencyUnavailable):
            self.service.bootstrap(token, "initial", ResourceName("Synthetic"), self.password)
        self.security.audit_available = True
        self.service.bootstrap(token, "initial", ResourceName("Synthetic"), self.password)

    def test_bootstrap_credential_storage_failure_rolls_back(self):
        token = self.service.arm("bootstrap")
        original = IdentityPostgresTransaction.run

        def fail_credentials(tx, sql, values=None):
            if sql.startswith("INSERT INTO identity.credentials"):
                raise RuntimeError("Injected credential persistence outage")
            return original(tx, sql, values)

        with patch.object(IdentityPostgresTransaction, "run", fail_credentials):
            with self.assertRaises(RuntimeError):
                self.service.bootstrap(token, "initial", ResourceName("Synthetic"), self.password)
        self.assertEqual(self.count("principals"), 0)
        self.service.bootstrap(token, "initial", ResourceName("Synthetic"), self.password)

    def test_recovery_replaces_password_revokes_sessions_and_rejects_replay(self):
        self.create()
        issued = self.login()
        token = self.service.arm("recovery", "identity-a")
        new = self.tokens.new()
        self.service.recover(token, new)
        with self.assertRaises(AuthorizationDenied):
            self.service.validate(issued.token)
        with self.assertRaises(AuthorizationDenied):
            self.service.recover(token, self.password)
        self.password = new
        self.service.validate(self.login().token)

    def test_recovery_does_not_reactivate_disabled_principal(self):
        self.create()
        token = self.service.arm("recovery", "identity-a")
        self.service.disable("identity-a")
        with self.assertRaises(AuthorizationDenied):
            self.service.recover(token, self.tokens.new())
        with self.store.begin() as tx:
            self.assertEqual(tx.principal("identity-a").status, AccountStatus.DISABLED)

    def test_recovery_concurrent_and_audit_rollback(self):
        self.create()
        token = self.service.arm("recovery", "identity-a")
        self.security.audit_available = False
        with self.assertRaises(DependencyUnavailable):
            self.service.recover(token, self.tokens.new())
        self.security.audit_available = True

        def redeem(_):
            try:
                self.service.recover(token, self.tokens.new())
                return True
            except AuthorizationDenied:
                return False

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sum(pool.map(redeem, range(2))), 1)

    def test_external_binding_unique_and_no_automatic_provisioning(self):
        self.create()
        reference = ExternalIdentityReference("issuer-a", "subject-a")
        with self.store.begin() as tx:
            tx.bind_external(reference, "identity-a")
            tx.commit_isolated()
        with self.assertRaises(ConcurrencyConflict), self.store.begin() as tx:
            tx.bind_external(reference, "identity-a")
        with self.store.begin() as tx:
            self.assertIsNone(tx.external(ExternalIdentityReference("issuer-b", "subject-a")))
            self.assertEqual(tx.external(reference), self.principal)

    def test_actual_identity_role_and_credential_permissions(self):
        with self.engine.connect() as connection:
            self.assertEqual(
                tuple(
                    connection.execute(
                        text(
                            "SELECT rolsuper,rolbypassrls,rolcreaterole "
                            "FROM pg_roles WHERE rolname=current_user"
                        )
                    ).one()
                ),
                (False, False, False),
            )
        for engine, sql in (
            (self.tenant, "SELECT verifier FROM identity.credentials"),
            (self.engine, "SELECT * FROM organization.organizations"),
            (self.engine, "SET ROLE eaag_s02_owner"),
            (self.engine, "TRUNCATE identity.principals"),
        ):
            with self.assertRaises(DBAPIError), engine.begin() as connection:
                connection.execute(text(sql))

    def test_session_validation_revocation_linearizes(self):
        self.create()
        issued = self.login()
        with ThreadPoolExecutor(max_workers=2) as pool:
            validate = pool.submit(self.service.validate, issued.token)
            revoke = pool.submit(self.service.logout, issued.token)
            revoke.result()
            try:
                validate.result()
            except AuthorizationDenied:
                pass
        with self.assertRaises(AuthorizationDenied):
            self.service.validate(issued.token)

    def test_authentication_cannot_access_tenant_repository(self):
        from eaag_application.organizations.ports import OrganizationScope
        from eaag_domain.values import OrganizationId
        from eaag_persistence.unit_of_work import PostgresUnitOfWork

        self.create()
        self.login()
        with self.assertRaises(AuthorizationDenied):
            with PostgresUnitOfWork(self.engine, OrganizationScope(OrganizationId("org-a"))):
                self.fail("Identity role must not impersonate tenant runtime")

    def test_authenticated_principal_does_not_authorize_organization_creation(self):
        from eaag_application.organizations import CreateOrganization
        from eaag_application.organizations.ports import PlatformScope, PrincipalFact
        from slice_fixtures import NAME, SETTINGS, isolated

        self.create()
        identity = self.service.validate(self.login().token)
        composition = isolated()
        composition.principals.facts[identity.principal] = PrincipalFact(identity.principal, True)
        with self.assertRaises(AuthorizationDenied):
            composition.service.create_organization(
                identity.principal,
                PlatformScope(),
                CreateOrganization(NAME, identity.principal, SETTINGS),
            )
        self.assertEqual(composition.store.snapshot().organization_count, 0)

    def test_credential_revocation_denies_login_and_existing_session(self):
        self.create()
        issued = self.login()
        with self.store.begin() as tx:
            tx.run("UPDATE identity.credentials SET revoked=true WHERE principal_id='identity-a'")
            tx.commit_isolated()
        with self.assertRaises(AuthorizationDenied):
            self.login()
        with self.assertRaises(AuthorizationDenied):
            self.service.validate(issued.token)

    def test_unknown_and_malformed_session_tokens_deny(self):
        for token in (self.tokens.new(), SecretText("invalid")):
            with self.assertRaises(AuthorizationDenied):
                self.service.validate(token)

    def test_duplicate_principal_and_stale_password_replacement_reject(self):
        self.create()
        with self.assertRaises(ConcurrencyConflict):
            self.create()
        with self.assertRaises(ConcurrencyConflict), self.store.begin() as tx:
            tx.replace_password("identity-a", self.passwords.hash(self.tokens.new()), 99)

    def test_recovery_expiry_revocation_and_invalid_authorization(self):
        self.create()
        token = self.service.arm("recovery", "identity-a")
        self.clock.value = AT + timedelta(minutes=10)
        with self.assertRaises(AuthorizationDenied):
            self.service.recover(token, self.tokens.new())
        self.clock.value = AT
        token = self.service.arm("recovery", "identity-a")
        self.service.cancel("recovery", token)
        for proof in (token, self.tokens.new()):
            with self.assertRaises(AuthorizationDenied):
                self.service.recover(proof, self.tokens.new())
        self.security.operator_allowed = False
        with self.assertRaises(AuthorizationDenied):
            self.service.arm("recovery", "identity-a")

    def test_login_audit_outage_does_not_create_session(self):
        self.create()
        self.security.audit_available = False
        with self.assertRaises(DependencyUnavailable):
            self.login()
        self.assertEqual(self.count("sessions"), 0)

    def test_mock_oidc_mapping_unknown_issuer_and_claims_do_not_provision(self):
        from unittest.mock import Mock

        self.create()
        verifier = Mock()
        verifier.verify.return_value = ExternalIdentityReference(
            "unknown-issuer", "unknown-subject"
        )
        with self.assertRaises(AuthorizationDenied):
            self.service.external_identity(
                verifier, self.tokens.new(), self.tokens.new(), self.tokens.new(), self.tokens.new()
            )
        verifier.verify.return_value = None
        with self.assertRaises(AuthorizationDenied):
            self.service.external_identity(
                verifier, self.tokens.new(), self.tokens.new(), self.tokens.new(), self.tokens.new()
            )
        self.assertEqual(self.count("principals"), 1)

    def test_local_authentication_without_network_access(self):
        import socket

        self.create()
        # PostgreSQL already uses an established libpq pool; local auth has no
        # Python HTTP/DNS/SSO/password-screening egress dependency.
        with patch.object(
            socket, "create_connection", side_effect=AssertionError("Unexpected network egress")
        ):
            self.service.validate(self.login().token)

    def test_hashing_dependency_failure_creates_no_principal(self):
        with patch.object(
            self.passwords, "hash", side_effect=DependencyUnavailable("Synthetic hash outage")
        ):
            with self.assertRaises(DependencyUnavailable):
                self.create()
        self.assertEqual(self.count("principals"), 0)

"""Shared real-service persistence contracts; SQL is explicit dedicated-target opt-in."""

import json
import os
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import patch

from eaag_domain.errors import AuthorizationDenied, DependencyUnavailable
from eaag_domain.identity import AccountStatus, Principal
from eaag_domain.values import ConcurrencyVersion, PrincipalReference, PrincipalType, ResourceName
from eaag_identity_adapters.controlled import compose, operator_channel
from eaag_identity_adapters.security import OpaqueTokens
from eaag_policy_engine.reference import ReferenceEvaluator

ROOT = Path(__file__).resolve().parents[2]
FP004_FINAL_PROFILE = os.environ.get("EAAG_FP004_FINAL_PROFILE") == "fp004-final-v1"


def _target_port():
    return 55487 if FP004_FINAL_PROFILE else 55484


class Clock:
    def __init__(self):
        self.value = datetime.now(UTC)

    def now(self):
        return self.value


class Contract:
    def account(self):
        key = OpaqueTokens().identifier()
        password = OpaqueTokens().new()
        with operator_channel():
            self.service.create_local(Principal(
                PrincipalReference(key, PrincipalType.HUMAN_USER),
                ResourceName("Synthetic Contract"),
                AccountStatus.ACTIVE, ConcurrencyVersion(1),
            ), password)
        return key, password

    def test_authentication_self_logout_and_old_session_denial(self):
        key, password = self.account()
        first = self.service.login(key, password)
        second = self.service.login(key, password)
        self.assertNotEqual(first.token, second.token)
        current = self.service.current_account(first.token, ReferenceEvaluator())
        self.assertEqual(current.reference.principal_id, key)
        self.service.logout(first.token)
        with self.assertRaises(AuthorizationDenied):
            self.service.validate(first.token)
        self.assertEqual(self.service.validate(second.token).principal.principal_id, key)

    def test_invalid_unknown_and_throttled_are_denied(self):
        key, password = self.account()
        for _ in range(5):
            with self.assertRaises(AuthorizationDenied):
                self.service.login(key, OpaqueTokens().new())
        with self.assertRaises(AuthorizationDenied):
            self.service.login(key, password)
        with self.assertRaises(AuthorizationDenied):
            self.service.login("unknown-" + key, password)

    def test_ordinary_disable_and_bootstrap_subject_protection(self):
        key, password = self.account()
        issued = self.service.login(key, password)
        with operator_channel():
            self.service.disable(key)
        with self.assertRaises(AuthorizationDenied):
            self.service.validate(issued.token)
        with self.assertRaises(AuthorizationDenied):
            self.service.login(key, password)
        with operator_channel(), self.assertRaises(AuthorizationDenied):
            self.service.disable("synthetic-fp004-bootstrap")

    def test_absolute_and_idle_expiry(self):
        for age in (timedelta(minutes=15), timedelta(hours=1)):
            key, password = self.account()
            issued = self.service.login(key, password)
            self.clock.value += age
            with self.assertRaises(AuthorizationDenied):
                self.service.validate(issued.token)
            self.clock.value -= age

    def test_credential_change_revokes_all_prior_sessions(self):
        key, password = self.account()
        issued = self.service.login(key, password)
        self.service.change_password(issued.token, password, OpaqueTokens().new())
        with self.assertRaises(AuthorizationDenied):
            self.service.validate(issued.token)
        with self.assertRaises(AuthorizationDenied):
            self.service.login(key, password)

    def test_fixed_window_boundary_and_no_reset_on_success(self):
        key = OpaqueTokens().identifier()
        now = self.clock.now()
        with self.store.begin() as tx:
            self.assertTrue(tx.reserve(key, now, 60, 2))
            self.assertTrue(tx.reserve(key, now + timedelta(seconds=59), 60, 2))
            self.assertFalse(tx.reserve(key, now + timedelta(seconds=59), 60, 2))
            self.assertTrue(tx.reserve(key, now + timedelta(seconds=60), 60, 2))
            tx.commit_isolated()

    def test_required_audit_failure_cannot_commit_revocation(self):
        key, password = self.account()
        issued = self.service.login(key, password)
        self.store.audit_available = False
        try:
            with self.assertRaises(DependencyUnavailable):
                self.service.logout(issued.token)
        finally:
            self.store.audit_available = True
        self.assertEqual(self.service.validate(issued.token).principal.principal_id, key)

    def test_required_audit_failure_cannot_publish_new_session(self):
        key, password = self.account()
        before = self.session_count(key)
        stage = self.participant.stage

        def fail(tx, action, outcome, principal_id):
            if action == "identity.session.create":
                return False
            return stage(tx, action, outcome, principal_id)

        with patch.object(self.participant, "stage", side_effect=fail):
            with self.assertRaises(DependencyUnavailable):
                self.service.login(key, password)
        self.assertEqual(self.session_count(key), before)

    def test_bootstrap_unique_with_no_rearming(self):
        with operator_channel(), self.assertRaises(AuthorizationDenied):
            self.service.arm("bootstrap")

    def test_concurrent_throttle_cannot_exceed_fixed_limit(self):
        key = OpaqueTokens().identifier()
        def reserve(_):
            with self.store.begin() as tx:
                allowed = tx.reserve(key, self.clock.now(), 60, 5)
                tx.commit_isolated()
                return allowed
        with ThreadPoolExecutor(4) as executor:
            self.assertEqual(sum(executor.map(reserve, range(12))), 5)


class MemoryContracts(Contract, unittest.TestCase):
    def setUp(self):
        self.clock = Clock()
        self.service, self.store, self.participant = compose(clock=self.clock)
        with operator_channel():
            proof = self.service.arm("bootstrap")
            self.service.bootstrap(proof, "synthetic-fp004-bootstrap",
                                   ResourceName("Synthetic Bootstrap"), OpaqueTokens().new())

    def tearDown(self):
        self.service.close()

    def session_count(self, key):
        return sum(s.principal_id == key for s in self.store.state.sessions.values())


@unittest.skipUnless(
    os.environ.get("EAAG_FP004_RUN_POSTGRESQL") == "1",
    "Dedicated FP004 PostgreSQL opt-in absent; NOT database validation",
)
class PostgreSQLContracts(Contract, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(ROOT / "scripts"))
        if FP004_FINAL_PROFILE:
            from eaag_persistence.fp004_final_configuration import acquire_final_store
            from fp004_final_lab import load_state, private_directory

            acquire_store = acquire_final_store
        else:
            from eaag_persistence.fp004_configuration import acquire_store
            from fp004_postgresql import load_state, private_directory

        cls.state = load_state()
        cls.directory = private_directory(cls.state)
        cls.credentials = cls.directory / "synthetic.json"
        cls.port = _target_port()
        store = acquire_store(cls.port, cls.directory / "runtime.json")
        service, _, participant = compose(store=store)
        try:
            if not cls.credentials.exists():
                password = OpaqueTokens().new()
                with operator_channel():
                    proof = service.arm("bootstrap")
                    original = participant.stage

                    def fail(tx, action, outcome, principal_id):
                        if action == "identity.bootstrap.complete":
                            return False
                        return original(tx, action, outcome, principal_id)

                    with patch.object(participant, "stage", side_effect=fail):
                        try:
                            service.bootstrap(
                                proof, "synthetic-fp004-bootstrap",
                                ResourceName("Synthetic Bootstrap"),
                                password,
                            )
                        except DependencyUnavailable:
                            pass
                        else:
                            raise AssertionError(
                                "Bootstrap committed despite failed mandatory Audit"
                            )
                    with store.begin() as tx:
                        if (
                            tx.initialized()
                            or tx.principal("synthetic-fp004-bootstrap") is not None
                        ):
                            raise AssertionError("Partial bootstrap survived rollback")
                    service.bootstrap(
                        proof, "synthetic-fp004-bootstrap", ResourceName("Synthetic Bootstrap"),
                        password,
                    )
                cls.credentials.write_text(json.dumps({
                    "principalId": "synthetic-fp004-bootstrap", "password": password.value,
                }), encoding="utf-8")
        finally:
            service.close()

    def setUp(self):
        if FP004_FINAL_PROFILE:
            from eaag_persistence.fp004_final_configuration import acquire_final_store
            acquire_store = acquire_final_store
        else:
            from eaag_persistence.fp004_configuration import acquire_store

        self.clock = Clock()
        self.service, self.store, self.participant = compose(
            clock=self.clock,
            store=acquire_store(self.port, self.directory / "runtime.json"),
        )

    def tearDown(self):
        self.service.close()

    def session_count(self, key):
        with self.store.begin() as tx:
            return tx.run(
                "SELECT count(*) FROM identity.sessions WHERE principal_id=:id", {"id": key},
            ).scalar_one()

    def test_canonical_platform_history_integrity_and_direct_table_denial(self):
        from eaag_persistence.fp004_identity import reconstruct_platform

        key, password = self.account()
        with self.assertRaises(AuthorizationDenied):
            self.service.login(key, OpaqueTokens().new())
        issued = self.service.login(key, password)
        with self.store.begin() as tx:
            rows = tx.run("SELECT * FROM audit.fp004_platform_history()").mappings().all()
            records = reconstruct_platform(rows)
            self.assertGreater(len(records), 0)
            self.assertTrue(all(r.event.scope.kind == "platform" for r in records))
            representation = repr(records)
            self.assertNotIn(password.value, representation)
            self.assertNotIn(issued.token.value, representation)
            self.assertTrue(any(
                record.event.action == "identity.login"
                and record.event.outcome.value == "denied"
                and record.event.actor_resolution.value == "unresolved"
                for record in records
            ))
        for statement in (
            "SELECT * FROM audit.events",
            "UPDATE audit.events SET outcome='succeeded'",
            "SELECT * FROM organization.organizations",
        ):
            with self.assertRaises(Exception), self.store.begin() as tx:
                tx.run(statement)

    def test_organization_runtime_cannot_use_platform_capabilities(self):
        with self.store.begin() as tx:
            for role in ("eaag_s02_runtime", "eaag_s06_audit", "eaag_s06_read"):
                allowed = tx.run(
                    "SELECT has_function_privilege(:role,"
                    "'audit.fp004_platform_history()','EXECUTE')", {"role": role},
                ).scalar_one()
                self.assertFalse(allowed)

    def test_real_database_audit_failure_rolls_back_session_and_revocation(self):
        key, password = self.account()
        issued = self.service.login(key, password)
        before = self.session_count(key)
        original = self.participant.stage

        def fail(tx, action, outcome, principal_id):
            if action in {"identity.session.create", "identity.session.revoke"}:
                # Actual PostgreSQL statement error, under the same runtime
                # transaction; no role/permission/schema changes or fake repository.
                tx.run("SELECT 1/0")
            return original(tx, action, outcome, principal_id)

        with patch.object(self.participant, "stage", side_effect=fail):
            with self.assertRaises(Exception):
                self.service.login(key, password)
            with self.assertRaises(Exception):
                self.service.logout(issued.token)
        self.assertEqual(self.session_count(key), before)
        self.assertEqual(self.service.validate(issued.token).principal.principal_id, key)

    def test_actual_organization_audit_and_rls_remain_separate_from_platform(self):
        from sqlalchemy import text
        if FP004_FINAL_PROFILE:
            from fp004_final_lab import check_admin, engine_for
        else:
            from fp004_postgresql import check_admin, engine_for
        from eaag_domain.audit import ActorResolution, AuditEvent, EventType, Outcome
        from eaag_domain.governance import Scope
        from eaag_domain.values import OrganizationId
        from eaag_persistence.audit import PostgresAuditStore

        # Legitimate synthetic organization Audit test scopes, never a dummy
        # organization attached to a platform event. Existing owning capability
        # contracts accept explicitly acquired scope without an organization FK.
        org_a, org_b = (
            OrganizationId(OpaqueTokens().identifier()),
            OrganizationId(OpaqueTokens().identifier()),
        )
        actor = PrincipalReference("synthetic-fp004-bootstrap", PrincipalType.HUMAN_USER)
        admin = engine_for(self.state)
        events = []
        try:
            for org in (org_a, org_b):
                event = AuditEvent(
                    OpaqueTokens().identifier(), EventType.AUTHENTICATION, self.clock.now(),
                    Scope("organization", org), "fp004.audit.scope-test", Outcome.SUCCEEDED,
                    "controlled-identity", "req-" + OpaqueTokens().identifier(),
                    "req-" + OpaqueTokens().identifier(), "internal",
                    ActorResolution.AUTHENTICATED, principal=actor,
                )
                with admin.begin() as connection:
                    check_admin(connection, self.state)
                    connection.execute(text("SET LOCAL ROLE eaag_s06_audit"))
                    connection.execute(
                        text("SELECT set_config('eaag.organization_id',:org,true)"),
                        {"org": org.value},
                    )
                    record = PostgresAuditStore(
                        admin, org, reader=admin,
                    ).append_intent_on(connection, event)
                    self.assertEqual(record.event.scope, Scope("organization", org))
                events.append(event)
            with admin.begin() as connection:
                check_admin(connection, self.state)
                connection.execute(text("SET LOCAL ROLE eaag_s06_audit_reader"))
                connection.execute(
                    text("SELECT set_config('eaag.organization_id',:org,true)"),
                    {"org": org_a.value},
                )
                visible = connection.execute(text(
                    "SELECT audit_event_id FROM audit.events "
                    "WHERE audit_event_id IN (:a,:b) OR scope_type='platform'"
                ), {"a": events[0].audit_event_id, "b": events[1].audit_event_id}).scalars().all()
                self.assertEqual(visible, [events[0].audit_event_id])
            with self.store.begin() as tx:
                records = tx.run("SELECT * FROM audit.fp004_platform_history()").mappings().all()
                self.assertTrue(all(r["organization_id"] is None for r in records))
                self.assertFalse(any(r["audit_event_id"] in {
                    event.audit_event_id for event in events
                } for r in records))
        finally:
            admin.dispose()

    def test_missing_platform_outbox_fails_closed_in_rollback_only_fault(self):
        from sqlalchemy import text
        if FP004_FINAL_PROFILE:
            from fp004_final_lab import check_admin, engine_for
        else:
            from fp004_postgresql import check_admin, engine_for

        with self.store.begin() as tx:
            event_id = tx.run(
                "SELECT audit_event_id FROM audit.fp004_platform_history() "
                "ORDER BY sequence DESC LIMIT 1"
            ).scalar_one()
        admin = engine_for(self.state)
        try:
            with admin.connect() as connection:
                transaction = connection.begin()
                try:
                    check_admin(connection, self.state)
                    connection.execute(text(
                        "DELETE FROM audit.outbox WHERE audit_event_id=:id"
                    ), {"id": event_id})
                    connection.execute(text(
                        "SET LOCAL SESSION AUTHORIZATION eaag_s03_identity"
                    ))
                    with self.assertRaises(Exception) as caught:
                        connection.execute(text("SELECT * FROM audit.fp004_platform_history()"))
                    self.assertEqual(caught.exception.orig.sqlstate, "23514")
                finally:
                    transaction.rollback()
                check_admin(connection, self.state)
            # The fault was never committed; normal runtime remains usable.
            with self.store.begin() as tx:
                self.assertGreater(len(tx.run(
                    "SELECT * FROM audit.fp004_platform_history()"
                ).all()), 0)
        finally:
            admin.dispose()

    def test_platform_capability_rejects_mismatched_event_and_forbidden_action(self):
        for action in ("organization.delete", "identity.session.create"):
            with self.assertRaises(Exception), self.store.begin() as tx:
                tx.run(
                    "SELECT * FROM audit.fp004_append_identity("
                    ":id,'resource-read',:now,NULL,NULL,:action,'denied',"
                    "'controlled-identity','req-negative','req-negative','unresolved',NULL,:digest)",
                    {"id": OpaqueTokens().identifier(), "now": self.clock.now(),
                     "action": action, "digest": "0" * 64},
                )

    def test_concurrent_session_revocation_is_fail_closed(self):
        key, password = self.account()
        issued = self.service.login(key, password)

        def work(index):
            if index % 2:
                self.service.logout(issued.token)
                return "revoked"
            try:
                self.service.validate(issued.token)
                return "valid-before-revocation"
            except AuthorizationDenied:
                return "denied"

        with ThreadPoolExecutor(4) as executor:
            results = list(executor.map(work, range(8)))
        self.assertIn("revoked", results)
        with self.assertRaises(AuthorizationDenied):
            self.service.validate(issued.token)

    def test_actual_target_wrong_role_marker_and_revision_are_rejected(self):
        if FP004_FINAL_PROFILE:
            from eaag_persistence.fp004_final_target import (
                FP004FinalTargetVerifier as TargetVerifier,
            )
            from fp004_final_lab import check_admin, engine_for

            marker_target = "eaag_persistence.fp004_final_target.MARKER"
        else:
            from eaag_persistence.fp004_target import FP004TargetVerifier as TargetVerifier
            from fp004_postgresql import check_admin, engine_for

            marker_target = "eaag_persistence.fp004_target.MARKER"

        verifier = TargetVerifier(self.port)
        with self.store.engine.connect() as connection:
            with self.assertRaises(AuthorizationDenied):
                # Actual final database does not satisfy the older base-only profile.
                verifier.verify_on(connection)
            with patch(marker_target, "not-the-deployment-marker"):
                with self.assertRaises(AuthorizationDenied):
                    verifier.verify_on(connection, require_platform_audit=True)
        admin = engine_for(self.state)
        try:
            with admin.connect() as connection:
                check_admin(connection, self.state)
                with self.assertRaises(AuthorizationDenied):
                    verifier.verify_on(connection, require_platform_audit=True)
        finally:
            admin.dispose()

    def test_real_session_write_failure_rolls_back_insert(self):
        from eaag_persistence.fp004_identity import CanonicalIdentityTransaction

        key, password = self.account()
        before = self.session_count(key)
        original = CanonicalIdentityTransaction.add_session

        def fail_after_insert(tx, session):
            original(tx, session)
            tx.run("SELECT 1/0")

        with patch.object(CanonicalIdentityTransaction, "add_session", new=fail_after_insert):
            with self.assertRaises(Exception):
                self.service.login(key, password)
        self.assertEqual(self.session_count(key), before)

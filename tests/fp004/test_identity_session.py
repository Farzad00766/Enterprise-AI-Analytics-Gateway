"""Real service/Argon2/canonical Audit integration with controlled memory; no PostgreSQL."""

import asyncio
import json
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from uuid import UUID
from unittest.mock import Mock

from eaag_control_plane.identity_runtime import LOGIN, LOGOUT, ME, create_identity_app
from eaag_control_plane.runtime import ExecutionMode, RuntimeConfig
from eaag_domain.errors import AuthorizationDenied, DependencyUnavailable, InvalidValue
from eaag_domain.identity import AccountStatus, Principal
from eaag_domain.policy import Effect, Evaluation
from eaag_domain.values import ConcurrencyVersion, PrincipalReference, PrincipalType, ResourceName
from eaag_identity_adapters.controlled import compose, operator_channel
from eaag_identity_adapters.security import OpaqueTokens
from eaag_policy_engine.identity_self import PrincipalSelfContext
from eaag_policy_engine.reference import ReferenceEvaluator


class Clock:
    def __init__(self):
        self.value = datetime.now(UTC)

    def now(self):
        return self.value


class Services(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()
        self.service, self.store, self.participant = compose(clock=self.clock)
        self.password = OpaqueTokens().new()
        self.bootstrap()

    def bootstrap(self):
        with operator_channel():
            cap = self.service.arm("bootstrap")
            self.service.bootstrap(
                cap, "synthetic-owner", ResourceName("Synthetic Owner"), self.password,
            )

    def login(self):
        return self.service.login(
            "synthetic-owner", self.password, trusted_origin="numeric-loopback",
        )

    def test_real_login_unique_opaque_sessions_and_digest_storage(self):
        first, second = self.login(), self.login()
        self.assertNotEqual(first.token, second.token)
        self.assertNotIn(first.token.value, repr(self.store.state))
        self.assertEqual(
            self.service.validate(first.token).principal.principal_id, "synthetic-owner",
        )

    def test_unknown_and_wrong_password_uniform_denial(self):
        for key in ("synthetic-owner", "unknown-owner"):
            with self.assertRaisesRegex(AuthorizationDenied, "Authentication failed"):
                self.service.login(key, OpaqueTokens().new())

    def test_throttle_cannot_be_evaded_by_changing_origins(self):
        for _ in range(5):
            with self.assertRaises(AuthorizationDenied):
                self.service.login("synthetic-owner", OpaqueTokens().new())
        with self.assertRaises(AuthorizationDenied):
            self.login()

    def test_expiration_exact_idle_and_absolute(self):
        session = self.login()
        self.clock.value += timedelta(minutes=15)
        with self.assertRaises(AuthorizationDenied):
            self.service.validate(session.token)
        fresh = self.login()
        self.clock.value += timedelta(hours=1)
        with self.assertRaises(AuthorizationDenied):
            self.service.validate(fresh.token)

    def test_logout_revocation_and_repeat(self):
        session = self.login()
        self.service.logout(session.token)
        self.service.logout(session.token)
        with self.assertRaises(AuthorizationDenied):
            self.service.validate(session.token)

    def test_disable_revokes_all_sessions(self):
        with operator_channel():
            self.service.create_local(Principal(
                PrincipalReference("synthetic-ordinary", PrincipalType.HUMAN_USER),
                ResourceName("Synthetic Ordinary"), AccountStatus.ACTIVE, ConcurrencyVersion(1),
            ), self.password)
        session = self.service.login("synthetic-ordinary", self.password)
        with operator_channel():
            self.service.disable("synthetic-ordinary")
        for work in (
            lambda: self.service.validate(session.token),
            lambda: self.service.login("synthetic-ordinary", self.password),
        ):
            with self.assertRaises(AuthorizationDenied):
                work()

    def test_bootstrap_subject_cannot_be_disabled_or_session_invalidated_by_bypass(self):
        session = self.login()
        with operator_channel(), self.assertRaises(AuthorizationDenied):
            self.service.disable("synthetic-owner")
        self.assertEqual(self.service.validate(session.token).principal.principal_id, "synthetic-owner")

    def test_fixed_throttle_window_boundary_matches_persistent_contract(self):
        now = self.clock.now()
        with self.store.begin() as tx:
            self.assertTrue(tx.reserve("contract-bucket", now, 60, 2))
            self.assertTrue(tx.reserve("contract-bucket", now + timedelta(seconds=59), 60, 2))
            self.assertFalse(tx.reserve("contract-bucket", now + timedelta(seconds=59), 60, 2))
            self.assertTrue(tx.reserve("contract-bucket", now + timedelta(seconds=60), 60, 2))
            tx.commit_isolated()

    def test_current_account_policy_and_audit_share_one_transaction(self):
        session = self.login()
        principal = self.service.current_account(session.token, ReferenceEvaluator())
        self.assertEqual(principal.reference.principal_id, "synthetic-owner")
        self.assertFalse(hasattr(principal, "verifier"))
        with self.assertRaises(DependencyUnavailable):
            self.service.current_account(session.token, None)
        before = self.store.state
        self.store.audit_available = False
        with self.assertRaises(DependencyUnavailable):
            self.service.current_account(session.token, ReferenceEvaluator())
        self.assertIs(self.store.state, before)

    def test_current_account_uses_only_store_port_and_denies_policy_failure(self):
        session = self.login()
        owner = self.store

        class PortOnlyStore:
            def begin(self):
                return owner.begin()

            def close(self):
                owner.close()

        self.service.store = PortOnlyStore()
        result = self.service.current_account(session.token, ReferenceEvaluator())
        self.assertEqual(result.reference.principal_id, "synthetic-owner")
        denied = Mock()
        denied.evaluate_current_principal.return_value = Evaluation(Effect.DENY, "explicit-deny")
        before = owner.state
        with self.assertRaises(AuthorizationDenied):
            self.service.current_account(session.token, denied)
        self.assertIs(owner.state, before)

    def test_password_change_invalidates_prior_sessions_without_disabling_bootstrap(self):
        first, second = self.login(), self.login()
        new_password = OpaqueTokens().new()
        self.service.change_password(first.token, self.password, new_password)
        for token in (first.token, second.token):
            with self.assertRaises(AuthorizationDenied):
                self.service.validate(token)
        with self.assertRaises(AuthorizationDenied):
            self.login()
        self.assertEqual(
            self.service.login("synthetic-owner", new_password).identity.principal.principal_id,
            "synthetic-owner",
        )

    def test_concurrent_throttle_reservations_cannot_exceed_limit(self):
        def reserve(_):
            with self.store.begin() as tx:
                allowed = tx.reserve("concurrent-contract", self.clock.now(), 60, 5)
                tx.commit_isolated()
                return allowed

        with ThreadPoolExecutor(8) as pool:
            results = list(pool.map(reserve, range(16)))
        self.assertEqual(sum(results), 5)

    def test_audit_failure_rolls_back_revocation(self):
        session = self.login()
        self.store.audit_available = False
        with self.assertRaises(DependencyUnavailable):
            self.service.logout(session.token)
        self.assertFalse(self.store.state.sessions[self.service.tokens.digest(session.token)].revoked)

    def test_bootstrap_permanent_within_installation_no_rearm(self):
        with operator_channel(), self.assertRaises(AuthorizationDenied):
            self.service.arm("bootstrap")
        self.assertEqual(self.store.state.initial_assignment.role_id, "candidate-initial-platform")

    def test_unarmed_operator_denied(self):
        with self.assertRaises(AuthorizationDenied):
            self.service.disable("synthetic-owner")

    def test_bootstrap_audit_failure_publishes_neither_account_nor_grant(self):
        service, store, _ = compose()
        with operator_channel():
            cap = service.arm("bootstrap")
            store.audit_available = False
            with self.assertRaises(DependencyUnavailable):
                service.bootstrap(cap, "synthetic-new", ResourceName("Synthetic"), self.password)
        self.assertFalse(store.state.initialized)
        self.assertFalse(store.state.principals)
        self.assertIsNone(store.state.initial_assignment)

    def test_credential_version_mismatch_and_foreign_session_binding_deny(self):
        from dataclasses import replace

        session = self.login()
        with self.store.begin() as tx:
            credential = tx.credential("synthetic-owner")
            tx.replace_password("synthetic-owner", credential.verifier, credential.version)
            tx.commit_isolated()
        with self.assertRaises(AuthorizationDenied):
            self.service.validate(session.token)
        with self.assertRaises(InvalidValue):
            replace(
                self.store.state.sessions[self.service.tokens.digest(session.token)],
                principal_id="foreign-principal",
            )

    def test_audit_is_canonical_secret_free_ordered(self):
        session = self.login()
        self.service.logout(session.token)
        entries = self.store.audit.pending(100)
        text = repr(entries)
        self.assertNotIn(self.password.value, text)
        self.assertNotIn(session.token.value, text)
        self.assertEqual([x.record.sequence for x in entries], list(range(1, len(entries) + 1)))

    def test_concurrent_bootstrap_single_winner_and_rollback(self):
        service, store, _ = compose()
        with operator_channel():
            cap = service.arm("bootstrap")
        def finish(number):
            try:
                service.bootstrap(
                    cap, f"synthetic-{number}", ResourceName("Synthetic"), self.password,
                )
                return True
            except AuthorizationDenied:
                return False
        # Operator capability is only required for actual grant staging.
        def trusted(number):
            with operator_channel():
                return finish(number)
        with ThreadPoolExecutor(2) as pool:
            results = list(pool.map(trusted, (1, 2)))
        self.assertEqual(results.count(True), 1)
        self.assertEqual(len(store.state.principals), 1)

    def test_principal_self_default_denial_cross_principal_action_and_production(self):
        identity = self.login().identity
        engine = ReferenceEvaluator()
        for target, action, mode in [
            ("foreign-principal", "identity.read-self", "controlled-development"),
            ("synthetic-owner", "organization.create", "controlled-development"),
            ("synthetic-owner", "identity.read-self", "production"),
        ]:
            result = engine.evaluate_identity_self(
                PrincipalSelfContext(identity, target, action, mode), self.clock.now(),
            )
            self.assertIs(result.effect, Effect.DENY)


class HTTP(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.clock = Clock()
        self.app = create_identity_app(
            RuntimeConfig(ExecutionMode.CONTROLLED_DEVELOPMENT), clock=self.clock,
        )
        self.lifecycle = self.app.runtime.lifespan()
        await self.lifecycle.__aenter__()
        self.password = OpaqueTokens().new()
        with operator_channel():
            proof = self.app.service.arm("bootstrap")
            self.app.service.bootstrap(
                proof, "synthetic-owner", ResourceName("Synthetic Owner"), self.password,
            )

    async def asyncTearDown(self):
        await self.lifecycle.__aexit__(None, None, None)

    async def request(self, path=ME, method="GET", body=b"", headers=None, raw=None):
        values = {b"host": b"127.0.0.1:8765"}
        values.update(headers or {})
        sent = []
        messages = [{"type": "http.request", "body": body, "more_body": False}]
        async def receive():
            return messages.pop(0) if messages else {"type": "http.disconnect"}
        async def send(value):
            sent.append(value)
        await self.app({
            "type": "http", "path": path, "raw_path": raw or path.encode(),
            "method": method, "query_string": b"", "headers": list(values.items()),
            "client": ("127.0.0.1", 3456), "server": ("127.0.0.1", 8765),
            "scheme": "http", "http_version": "1.1",
        }, receive, send)
        return sent[0]["status"], dict(sent[0]["headers"]), json.loads(sent[1]["body"])

    async def authenticate(self, principal_id="synthetic-owner"):
        return await self.request(LOGIN, "POST", json.dumps({
            "principalId": principal_id, "password": self.password.value,
        }).encode(), {
            b"origin": b"http://127.0.0.1:5173", b"x-eaag-csrf": b"1",
            b"content-type": b"application/json",
        })

    async def test_cookie_me_logout_and_reuse_denied(self):
        status, headers, body = await self.authenticate()
        self.assertEqual(status, 200)
        cookie = headers[b"set-cookie"]
        self.assertIn(b"HttpOnly; SameSite=Strict; Path=/api/v1/auth; Max-Age=3600", cookie)
        self.assertNotIn("token", body)
        session_cookie = cookie.split(b";", 1)[0]
        self.assertEqual((await self.request(headers={b"cookie": session_cookie}))[0], 200)
        status, headers, body = await self.request(LOGOUT, "POST", headers={
            b"origin": b"http://127.0.0.1:5173", b"x-eaag-csrf": b"1", b"cookie": session_cookie,
        })
        self.assertEqual(status, 200)
        self.assertIn(b"Max-Age=0", headers[b"set-cookie"])
        self.assertEqual((await self.request(headers={b"cookie": session_cookie}))[0], 401)

    async def test_unauthenticated_denied_server_correlation_no_secrets(self):
        status, headers, body = await self.request()
        self.assertEqual(status, 401)
        self.assertEqual(UUID(headers[b"x-request-id"].decode()).version, 4)
        self.assertEqual(headers[b"cache-control"], b"no-store")
        self.assertNotIn(self.password.value, str(body))

    async def test_host_spoofing_and_forwarded_identity_denied(self):
        for headers in [
            {b"host": b"localhost:8765"}, {b"x-principal-id": b"synthetic-owner"},
            {b"x-role": b"admin"}, {b"x-organization-id": b"foreign-org"},
            {b"x-forwarded-host": b"127.0.0.1:8765"},
        ]:
            self.assertEqual((await self.request(headers=headers))[0], 403)

    async def test_csrf_requires_exact_origin_and_custom_header(self):
        for headers in [{}, {b"origin": b"http://evil.example"}, {b"origin": b"http://127.0.0.1:5173"}]:
            self.assertEqual((await self.request(LOGOUT, "POST", headers=headers))[0], 403)

    async def test_method_encoded_path_and_unknown_path_denied(self):
        self.assertEqual((await self.request(method="POST"))[0], 405)
        self.assertEqual((await self.request(raw=b"/api/v1/auth/%6de"))[0], 404)
        self.assertEqual((await self.request(path="/api/v1/auth/users"))[0], 404)

    async def test_json_duplicate_fields_malformed_unsupported_type_and_size(self):
        base = {
            b"origin": b"http://127.0.0.1:5173", b"x-eaag-csrf": b"1",
            b"content-type": b"application/json",
        }
        for data in [b"{}", b"{", b'{"principalId":"a","principalId":"b","password":"x"}', b'[]']:
            self.assertEqual((await self.request(LOGIN, "POST", data, base))[0], 400)
        self.assertEqual((await self.request(LOGIN, "POST", b"x"*4097, base))[0], 413)
        base[b"content-type"] = b"text/plain"
        self.assertEqual((await self.request(LOGIN, "POST", b"x", base))[0], 415)

    async def test_audit_outage_not_ready_and_no_session(self):
        self.app.store.audit_available = False
        self.assertEqual((await self.authenticate())[0], 503)
        self.assertEqual(len(self.app.store.state.sessions), 0)
        self.assertEqual((await self.request(path="/api/v1/health/ready"))[0], 503)
        self.assertEqual((await self.request(path="/api/v1/health/live"))[0], 200)

    async def test_health_remains_bodyless_and_public(self):
        self.assertEqual((await self.request(path="/api/v1/health/live"))[0], 200)
        self.assertEqual((await self.request(path="/api/v1/health/live", body=b"x"))[0], 413)

    async def test_ambiguous_cookie_denied_and_policy_unavailable_fails_closed(self):
        _, headers, _ = await self.authenticate()
        cookie = headers[b"set-cookie"].split(b";", 1)[0]
        self.assertEqual((await self.request(headers={b"cookie": cookie+b"; "+cookie}))[0], 401)
        self.app.policy = None
        self.assertEqual((await self.request(headers={b"cookie": cookie}))[0], 503)

    async def test_http_expiration_revocation_and_disabled_account(self):
        for disposition in ("idle", "absolute", "revoked", "disabled"):
            principal_id = "synthetic-owner"
            if disposition == "disabled":
                principal_id = "synthetic-ordinary"
                with operator_channel():
                    self.app.service.create_local(Principal(
                        PrincipalReference(principal_id, PrincipalType.HUMAN_USER),
                        ResourceName("Synthetic Ordinary"), AccountStatus.ACTIVE,
                        ConcurrencyVersion(1),
                    ), self.password)
            _, headers, _ = await self.authenticate(principal_id)
            cookie = headers[b"set-cookie"].split(b";", 1)[0]
            if disposition == "idle":
                self.clock.value += timedelta(minutes=15)
            elif disposition == "absolute":
                self.clock.value += timedelta(hours=1)
            elif disposition == "revoked":
                from eaag_domain.identity import SecretText
                self.app.service.logout(SecretText(cookie.split(b"=", 1)[1].decode()))
            else:
                with operator_channel():
                    self.app.service.disable(principal_id)
            self.assertEqual((await self.request(headers={b"cookie": cookie}))[0], 401)

    async def test_login_csrf_negative_cases_do_not_issue_sessions(self):
        body = json.dumps({
            "principalId": "synthetic-owner", "password": self.password.value,
        }).encode()
        for extra in (
            {}, {b"origin": b"http://127.0.0.1:5173"},
            {b"origin": b"http://127.0.0.1:5173.evil", b"x-eaag-csrf": b"1"},
            {b"origin": b"http://127.0.0.1:5173", b"x-eaag-csrf": b"1",
             b"sec-fetch-site": b"cross-site"},
        ):
            status, headers, _ = await self.request(
                LOGIN, "POST", body, {b"content-type": b"application/json", **extra},
            )
            self.assertEqual(status, 403)
            self.assertNotIn(b"set-cookie", headers)
        self.assertFalse(self.app.store.state.sessions)

    async def test_login_rotates_existing_cookie_and_rejects_previous_session(self):
        _, headers, _ = await self.authenticate()
        old = headers[b"set-cookie"].split(b";", 1)[0]
        status, headers, _ = await self.request(LOGIN, "POST", json.dumps({
            "principalId": "synthetic-owner", "password": self.password.value,
        }).encode(), {
            b"origin": b"http://127.0.0.1:5173", b"x-eaag-csrf": b"1",
            b"content-type": b"application/json", b"cookie": old,
        })
        fresh = headers[b"set-cookie"].split(b";", 1)[0]
        self.assertEqual(status, 200)
        self.assertNotEqual(old, fresh)
        self.assertEqual((await self.request(headers={b"cookie": old}))[0], 401)
        self.assertEqual((await self.request(headers={b"cookie": fresh}))[0], 200)

    async def test_identity_body_deadline_never_issues_session_cookie(self):
        sent = []

        async def stalled_receive():
            await asyncio.Future()

        async def send(message):
            sent.append(message)

        await self.app({
            "type": "http", "path": LOGIN, "raw_path": LOGIN.encode(), "method": "POST",
            "query_string": b"", "headers": [
                (b"host", b"127.0.0.1:8765"), (b"origin", b"http://127.0.0.1:5173"),
                (b"x-eaag-csrf", b"1"), (b"content-type", b"application/json"),
            ],
            "client": ("127.0.0.1", 3456), "server": ("127.0.0.1", 8765),
            "scheme": "http", "http_version": "1.1",
        }, stalled_receive, send)
        self.assertEqual(sent[0]["status"], 504)
        self.assertNotIn(b"set-cookie", dict(sent[0]["headers"]))
        self.assertFalse(self.app.store.state.sessions)
        self.assertEqual(self.app.active, 0)

    async def test_global_admission_is_shared_with_health_and_released(self):
        release = asyncio.Event()
        entered = 0

        async def receive():
            nonlocal entered
            entered += 1
            await release.wait()
            return {"type": "http.request", "body": b"", "more_body": False}

        async def send(_):
            pass

        scope = {
            "type": "http", "path": ME, "raw_path": ME.encode(), "method": "GET",
            "query_string": b"", "headers": [(b"host", b"127.0.0.1:8765")],
            "client": ("127.0.0.1", 3456), "server": ("127.0.0.1", 8765),
            "scheme": "http", "http_version": "1.1",
        }
        tasks = [asyncio.create_task(self.app(scope, receive, send)) for _ in range(16)]
        try:
            async with asyncio.timeout(2):
                while entered < 16:
                    await asyncio.sleep(0)
            self.assertEqual((await self.request(path="/api/v1/health/live"))[0], 503)
        finally:
            release.set()
            await asyncio.gather(*tasks)
        self.assertEqual(self.app.active, 0)
        self.assertEqual((await self.request(path="/api/v1/health/live"))[0], 200)


if __name__ == "__main__":
    unittest.main()

"""Sanitized bootstrap diagnostics and lifecycle regression source.

No database, Docker, network or runtime process is used; fake application ports
exercise only the interactive boundary, cleanup lifecycle and diagnostic format.
"""

import contextlib
import io
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from eaag_control_plane import acc01_runtime
from eaag_domain.errors import (
    AuthorizationDenied, ConcurrencyConflict, DependencyUnavailable, DomainError,
    InvalidValue,
)
from eaag_domain.identity import AccountStatus, Principal, SecretText
from eaag_domain.values import (
    ConcurrencyVersion, PrincipalReference, PrincipalType, ResourceName,
)
from eaag_persistence.identity import IdentityPostgresTransaction


ADMIN = PrincipalReference("admin", PrincipalType.HUMAN_USER)
OPERATOR = PrincipalReference("operator", PrincipalType.HUMAN_USER)


def _principal(reference, name="Configured Principal", status=AccountStatus.ACTIVE):
    return Principal(reference, ResourceName(name), status, ConcurrencyVersion(1))


class _Transaction:
    def __init__(self, store):
        self.store = store

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def initialized(self):
        return self.store.initialized

    def principal(self, principal_id):
        return self.store.principals.get(principal_id)


class _IdentityStore:
    def __init__(self):
        self.ready = True
        self.initialized = False
        self.principals = {}
        self.closed = 0

    def runtime_ready(self):
        return self.ready

    def begin(self):
        return _Transaction(self)

    def close(self):
        self.closed += 1


class _Service:
    def __init__(self, store=None):
        self.store = store or _IdentityStore()
        self.armed = []
        self.bootstrapped = []
        self.created = []
        self.closed = 0
        self.fail_arm = None
        self.fail_bootstrap = None
        self.fail_create = None
        self.close_error = None

    def arm(self, kind):
        if self.fail_arm is not None:
            raise self.fail_arm
        self.armed.append(kind)
        return "synthetic-bootstrap-proof"

    def bootstrap(self, proof, principal_id, name, password):
        if self.fail_bootstrap is not None:
            raise self.fail_bootstrap
        self.bootstrapped.append((proof, principal_id, name, password))
        self.store.initialized = True
        self.store.principals[principal_id] = _principal(
            PrincipalReference(principal_id, PrincipalType.HUMAN_USER), name.value,
        )

    def create_local(self, principal, password):
        if self.fail_create is not None:
            raise self.fail_create
        if not isinstance(principal, Principal) or not isinstance(password, SecretText):
            raise InvalidValue("Typed principal and secret required")
        principal.require_active(human=True)
        self.created.append((principal, password))
        self.store.principals[principal.reference.principal_id] = principal

    def close(self):
        self.closed += 1
        if self.close_error is not None:
            raise self.close_error


class _ManagementStore:
    def __init__(self):
        self.ready = True
        self.closed = 0
        self.close_error = None

    def runtime_ready(self):
        return self.ready

    def close(self):
        self.closed += 1
        if self.close_error is not None:
            raise self.close_error


class BootstrapDiagnostics(unittest.TestCase):
    def invoke(self, service=None, management=None, *, inputs=None, secrets_in=None, config=None):
        service = service or _Service()
        management = management or _ManagementStore()
        app = SimpleNamespace(service=service, management_store=management)
        args = SimpleNamespace(console_directory=None)
        config = config or (
            "acc01-" + "a" * 32, "123", "admin", "operator", Path("."),
        )
        if inputs is None:
            inputs = ["admin\r", "Synthetic Admin\r"]
        if secrets_in is None:
            secrets_in = ["synthetic-password-123\r", "synthetic-password-123\r"]
        stdout = io.StringIO()
        failure = None
        code = None
        with patch.object(acc01_runtime, "_application", return_value=(app, app)), \
                patch.object(acc01_runtime, "_configuration", return_value=config), \
                patch.object(acc01_runtime.sys.stdin, "isatty", return_value=True), \
                patch("builtins.input", side_effect=list(inputs)), \
                patch(
                    "eaag_control_plane.acc01_runtime.getpass.getpass",
                    side_effect=list(secrets_in),
                ), \
                patch(
                    "eaag_identity_adapters.controlled.operator_channel",
                    side_effect=lambda: contextlib.nullcontext(),
                ), \
                contextlib.redirect_stdout(stdout):
            try:
                code = acc01_runtime.bootstrap(args)
            except acc01_runtime._BootstrapDiagnostic as error:
                failure = error
        return SimpleNamespace(
            code=code, failure=failure, stdout=stdout.getvalue(),
            service=service, management=management, app=app,
        )

    def test_interactive_line_endings_are_normalized_without_trimming_secrets(self):
        with patch("builtins.input", return_value="admin\r") as prompt:
            self.assertEqual(acc01_runtime._read_user_line("Principal: "), "admin")
        prompt.assert_called_once_with("Principal: ")
        with patch("eaag_control_plane.acc01_runtime.getpass.getpass", return_value="password\r\n"):
            self.assertEqual(
                acc01_runtime._read_user_line("Password: ", secret=True),
                "password",
            )

    def test_safe_categories_and_format_do_not_expose_exception_messages(self):
        self.assertEqual(
            acc01_runtime._safe_category(AuthorizationDenied("private detail")),
            "authorization_denied",
        )
        self.assertEqual(
            acc01_runtime._safe_category(DependencyUnavailable("private detail")),
            "dependency_unavailable",
        )
        self.assertEqual(acc01_runtime._safe_category(InvalidValue("private detail")), "invalid_input")
        self.assertEqual(
            acc01_runtime._safe_category(ConcurrencyConflict("private detail")), "conflict"
        )
        self.assertEqual(acc01_runtime._safe_category(DomainError("private detail")), "domain_rejected")
        self.assertEqual(acc01_runtime._safe_category(EOFError("private detail")), "input_closed")
        self.assertEqual(acc01_runtime._safe_category(KeyboardInterrupt()), "interrupted")
        self.assertEqual(acc01_runtime._safe_category(ValueError("private detail")), "unexpected_failure")
        failure = acc01_runtime._BootstrapDiagnostic(
            "principal_id_validation", "authorization_denied", "42501",
        )
        rendered = acc01_runtime.format_bootstrap_failure(failure)
        self.assertEqual(
            rendered,
            "ACC-01 command failed closed; code=ACC01_BOOTSTRAP_FAILED; "
            "stage=principal_id_validation; category=authorization_denied; "
            "sqlstate=42501; state=unavailable",
        )
        self.assertNotIn("private detail", rendered)
        cleanup = acc01_runtime._BootstrapDiagnostic(
            "application_shutdown", "unexpected_failure", resource="management_store",
        )
        combined = acc01_runtime._BootstrapDiagnostic(
            "identity_bootstrap", "dependency_unavailable", "23514",
            state={
                "identity_initialized": False, "administrator": "present",
                "operator": "absent",
            },
            cleanup=(cleanup,),
        )
        rendered = acc01_runtime.format_bootstrap_failure(combined)
        self.assertIn("stage=identity_bootstrap; category=dependency_unavailable; sqlstate=23514", rendered)
        self.assertIn("state=identity_initialized=false,administrator=present,operator=absent", rendered)
        self.assertIn(
            "secondary=stage=application_shutdown,category=unexpected_failure,"
            "resource=management_store",
            rendered,
        )
        unsafe = acc01_runtime._BootstrapDiagnostic(
            "identity_bootstrap", "unexpected_failure", "BAD VALUE",
        )
        self.assertNotIn("sqlstate=", acc01_runtime.format_bootstrap_failure(unsafe))
        self.assertNotIn("private detail", rendered)

    def test_main_emits_safe_diagnostic_for_bootstrap_failure(self):
        failure = acc01_runtime._BootstrapDiagnostic(
            "identity_readiness", "dependency_unavailable",
        )
        stderr = io.StringIO()
        with patch.object(acc01_runtime, "bootstrap", side_effect=failure), \
                contextlib.redirect_stderr(stderr):
            self.assertEqual(acc01_runtime.main(["bootstrap"]), 1)
        self.assertEqual(
            stderr.getvalue().strip(),
            "ACC-01 command failed closed; code=ACC01_BOOTSTRAP_FAILED; "
            "stage=identity_readiness; category=dependency_unavailable; state=unavailable",
        )

    def test_successful_complete_bootstrap_lifecycle_accepts_normalized_inputs(self):
        result = self.invoke()
        self.assertIsNone(result.failure)
        self.assertEqual(result.code, 0)
        self.assertEqual(result.service.armed, ["bootstrap"])
        self.assertEqual(len(result.service.bootstrapped), 1)
        proof, principal_id, name, password = result.service.bootstrapped[0]
        self.assertEqual(proof, "synthetic-bootstrap-proof")
        self.assertEqual(principal_id, "admin")
        self.assertEqual(name, ResourceName("Synthetic Admin"))
        self.assertEqual(password.value, "synthetic-password-123")
        self.assertEqual(len(result.service.created), 1)
        operator, operator_password = result.service.created[0]
        self.assertIsInstance(operator, Principal)
        self.assertIsInstance(operator_password, SecretText)
        self.assertEqual(operator.reference, OPERATOR)
        self.assertEqual(operator.display_name, ResourceName("ACC-01 synthetic issuer principal"))
        self.assertEqual(operator.status, AccountStatus.ACTIVE)
        self.assertEqual(operator.version, ConcurrencyVersion(1))
        self.assertGreaterEqual(len(operator_password.value), 15)
        self.assertNotIn(password.value, result.stdout)
        self.assertNotIn(operator_password.value, result.stdout)
        self.assertIn("ACC-01 bootstrap state: identity_initialized=false; administrator=absent; operator=absent",
                      result.stdout)
        self.assertIn("ACC-01 durable bootstrap completed; credentials and tokens were not displayed.",
                      result.stdout)
        self.assertEqual((result.management.closed, result.service.closed), (1, 1))

    def test_password_mismatch_fails_before_arm_or_mutation(self):
        result = self.invoke(
            secrets_in=["synthetic-password-123\r", "synthetic-password-456\r"],
        )
        failure = result.failure
        self.assertIsNotNone(failure)
        self.assertEqual(failure.stage, "password_validation")
        self.assertEqual(failure.category, "invalid_input")
        self.assertEqual(failure.cleanup, ())
        self.assertEqual(
            failure.state,
            {"identity_initialized": False, "administrator": "absent", "operator": "absent"},
        )
        self.assertEqual(result.service.armed, [])
        self.assertEqual(result.service.bootstrapped, [])
        self.assertEqual(result.service.created, [])
        self.assertEqual((result.management.closed, result.service.closed), (1, 1))
        self.assertNotIn("durable bootstrap completed", result.stdout)
        rendered = acc01_runtime.format_bootstrap_failure(failure)
        for secret in ("synthetic-password-123", "synthetic-password-456"):
            self.assertNotIn(secret, rendered)
            self.assertNotIn(secret, result.stdout)

    def test_password_policy_failure_preserves_bootstrap_stage(self):
        service = _Service()
        service.fail_bootstrap = InvalidValue(
            "Password does not meet policy synthetic-password-123",
        )
        result = self.invoke(service=service)
        failure = result.failure
        self.assertIsNotNone(failure)
        self.assertEqual(failure.stage, "identity_bootstrap")
        self.assertEqual(failure.category, "invalid_input")
        self.assertEqual(failure.state, {
            "identity_initialized": False, "administrator": "absent", "operator": "absent",
        })
        self.assertEqual(result.service.armed, ["bootstrap"])
        self.assertEqual(result.service.created, [])
        self.assertEqual((result.management.closed, result.service.closed), (1, 1))
        rendered = acc01_runtime.format_bootstrap_failure(failure)
        self.assertNotIn("synthetic-password-123", rendered)
        self.assertNotIn("Password does not meet policy", rendered)

    def test_identity_bootstrap_failure_preserves_stage_and_safe_sqlstate(self):
        service = _Service()
        error = DependencyUnavailable("private DSN postgresql://secret-value")
        error.diagnostic = {"sqlstate": "23514"}
        service.fail_bootstrap = error
        result = self.invoke(service=service)
        failure = result.failure
        self.assertIsNotNone(failure)
        self.assertEqual(failure.stage, "identity_bootstrap")
        self.assertEqual(failure.category, "dependency_unavailable")
        self.assertEqual(failure.sqlstate, "23514")
        self.assertEqual(failure.cleanup, ())
        self.assertEqual((result.management.closed, result.service.closed), (1, 1))
        rendered = acc01_runtime.format_bootstrap_failure(failure)
        self.assertIn("sqlstate=23514", rendered)
        self.assertNotIn("postgresql://", rendered)
        self.assertNotIn("secret-value", rendered)

    def test_operator_creation_failure_preserves_primary_stage_and_post_failure_state(self):
        service = _Service()
        service.fail_create = RuntimeError("private operator failure synthetic-secret")
        result = self.invoke(service=service)
        failure = result.failure
        self.assertIsNotNone(failure)
        self.assertEqual(failure.stage, "operator_principal_create")
        self.assertEqual(failure.category, "unexpected_failure")
        self.assertEqual(failure.cleanup, ())
        self.assertEqual(failure.state, {
            "identity_initialized": True, "administrator": "present", "operator": "absent",
        })
        self.assertEqual(len(result.service.bootstrapped), 1)
        self.assertEqual(result.service.created, [])
        self.assertEqual((result.management.closed, result.service.closed), (1, 1))
        self.assertNotIn("durable bootstrap completed", result.stdout)
        rendered = acc01_runtime.format_bootstrap_failure(failure)
        self.assertIn("state=identity_initialized=true,administrator=present,operator=absent", rendered)
        self.assertNotIn("private operator failure", rendered)
        self.assertNotIn("synthetic-secret", rendered)

    def test_shutdown_only_failure_is_reported_and_not_success(self):
        management = _ManagementStore()
        management.close_error = RuntimeError("private management cleanup synthetic-secret")
        service = _Service()
        result = self.invoke(service=service, management=management)
        failure = result.failure
        self.assertIsNotNone(failure)
        self.assertIsNone(result.code)
        self.assertEqual(failure.stage, "application_shutdown")
        self.assertEqual(failure.category, "unexpected_failure")
        self.assertEqual(failure.resource, "management_store")
        self.assertEqual(failure.cleanup, ())
        self.assertEqual(failure.state, {
            "identity_initialized": True, "administrator": "present", "operator": "present",
        })
        self.assertEqual((management.closed, service.closed), (1, 1))
        self.assertNotIn("durable bootstrap completed", result.stdout)
        rendered = acc01_runtime.format_bootstrap_failure(failure)
        self.assertIn("resource=management_store", rendered)
        self.assertNotIn("private management cleanup", rendered)
        self.assertNotIn("synthetic-secret", rendered)

    def test_simultaneous_primary_and_shutdown_failures_are_independent(self):
        service = _Service()
        service.fail_bootstrap = DependencyUnavailable("private primary DSN")
        service.close_error = RuntimeError("private identity cleanup")
        management = _ManagementStore()
        management.close_error = RuntimeError("private management cleanup")
        result = self.invoke(service=service, management=management)
        failure = result.failure
        self.assertIsNotNone(failure)
        self.assertEqual(failure.stage, "identity_bootstrap")
        self.assertEqual(failure.category, "dependency_unavailable")
        self.assertEqual(failure.state, {
            "identity_initialized": False, "administrator": "absent", "operator": "absent",
        })
        self.assertEqual(len(failure.cleanup), 2)
        self.assertEqual(
            {item.resource for item in failure.cleanup},
            {"management_store", "identity_service"},
        )
        for item in failure.cleanup:
            self.assertEqual(item.stage, "application_shutdown")
            self.assertEqual(item.category, "unexpected_failure")
        self.assertEqual((management.closed, service.closed), (1, 1))
        rendered = acc01_runtime.format_bootstrap_failure(failure)
        self.assertIn("stage=identity_bootstrap; category=dependency_unavailable", rendered)
        self.assertIn(
            "secondary=stage=application_shutdown,category=unexpected_failure,"
            "resource=management_store",
            rendered,
        )
        self.assertIn(
            "secondary=stage=application_shutdown,category=unexpected_failure,"
            "resource=identity_service",
            rendered,
        )
        for private in ("private primary DSN", "private identity cleanup", "private management cleanup"):
            self.assertNotIn(private, rendered)

    def test_safe_recovery_initialized_admin_missing_operator_and_idempotent_complete(self):
        store = _IdentityStore()
        store.initialized = True
        store.principals["admin"] = _principal(ADMIN, "Existing Admin")
        partial = self.invoke(service=_Service(store), inputs=[], secrets_in=[])
        self.assertIsNone(partial.failure)
        self.assertEqual(partial.code, 0)
        self.assertEqual(partial.service.armed, [])
        self.assertEqual(partial.service.bootstrapped, [])
        self.assertEqual(len(partial.service.created), 1)
        operator, _ = partial.service.created[0]
        self.assertIsInstance(operator, Principal)
        self.assertEqual(operator.reference, OPERATOR)
        self.assertIn(
            "ACC-01 bootstrap state: identity_initialized=true; "
            "administrator=present; operator=absent",
            partial.stdout,
        )
        self.assertIn("durable bootstrap completed", partial.stdout)
        self.assertEqual((partial.management.closed, partial.service.closed), (1, 1))

        complete = self.invoke(service=_Service(store), inputs=[], secrets_in=[])
        self.assertIsNone(complete.failure)
        self.assertEqual(complete.code, 0)
        self.assertEqual(complete.service.armed, [])
        self.assertEqual(complete.service.bootstrapped, [])
        self.assertEqual(complete.service.created, [])
        self.assertIn(
            "ACC-01 bootstrap state: identity_initialized=true; "
            "administrator=present; operator=present",
            complete.stdout,
        )
        self.assertIn("durable bootstrap completed", complete.stdout)

    def test_rejects_inconsistent_or_unauthorized_existing_states(self):
        scenarios = (
            ("uninitialized administrator", False, {"admin": _principal(ADMIN)}),
            ("uninitialized operator", False, {"operator": _principal(OPERATOR)}),
            ("initialized missing administrator", True, {}),
            (
                "disabled administrator",
                True,
                {"admin": _principal(ADMIN, status=AccountStatus.DISABLED)},
            ),
            (
                "disabled operator",
                True,
                {
                    "admin": _principal(ADMIN),
                    "operator": _principal(OPERATOR, status=AccountStatus.DISABLED),
                },
            ),
            (
                "wrong administrator type",
                True,
                {
                    "admin": _principal(PrincipalReference(
                        "admin", PrincipalType.SERVICE_ACCOUNT,
                    )),
                },
            ),
        )
        for label, initialized, principals in scenarios:
            with self.subTest(label=label):
                store = _IdentityStore()
                store.initialized = initialized
                store.principals = principals
                result = self.invoke(service=_Service(store), inputs=[], secrets_in=[])
                failure = result.failure
                self.assertIsNotNone(failure)
                self.assertEqual(failure.stage, "state_validation")
                self.assertEqual(failure.category, "authorization_denied")
                self.assertEqual(result.service.armed, [])
                self.assertEqual(result.service.bootstrapped, [])
                self.assertEqual(result.service.created, [])
                self.assertEqual((result.management.closed, result.service.closed), (1, 1))
                self.assertNotIn("durable bootstrap completed", result.stdout)
                rendered = acc01_runtime.format_bootstrap_failure(failure)
                self.assertNotIn("principal=admin", rendered)
                self.assertNotIn("principal=operator", rendered)

    def test_diagnostic_secret_non_disclosure(self):
        config = (
            "acc01-" + "b" * 32, "987654321", "configuredadmin", "configuredoperator", Path("."),
        )
        service = _Service()
        detail = (
            "postgresql://configuredadmin:SUPER_SECRET_SENTINEL_0123456789@127.0.0.1/db "
            "SELECT secret"
        )
        error = DependencyUnavailable(detail)
        error.diagnostic = {"sqlstate": "private-sqlstate"}
        service.fail_bootstrap = error
        result = self.invoke(
            service=service, config=config,
            inputs=["configuredadmin\r", "Synthetic Admin\r"],
            secrets_in=["synthetic-password-123\r", "synthetic-password-123\r"],
        )
        failure = result.failure
        self.assertIsNotNone(failure)
        rendered = acc01_runtime.format_bootstrap_failure(failure)
        for private in (
            "configuredadmin", "configuredoperator", "acc01-" + "b" * 32,
            "SUPER_SECRET_SENTINEL_0123456789", "postgresql://", "SELECT secret",
            "synthetic-password-123", "Synthetic Admin", "private-sqlstate",
        ):
            self.assertNotIn(private, rendered)
            self.assertNotIn(private, result.stdout)


class _FakeConnection:
    def __init__(self, rollback_error=None, close_error=None):
        self.rollback_error = rollback_error
        self.close_error = close_error
        self.rollback_calls = 0
        self.close_calls = 0

    def rollback(self):
        self.rollback_calls += 1
        if self.rollback_error is not None:
            raise self.rollback_error

    def close(self):
        self.close_calls += 1
        if self.close_error is not None:
            raise self.close_error


class TransactionCleanupDiagnostics(unittest.TestCase):
    def test_transaction_cleanup_preserves_primary_failure(self):
        transaction = IdentityPostgresTransaction.__new__(IdentityPostgresTransaction)
        connection = _FakeConnection(
            rollback_error=RuntimeError("private rollback detail"),
            close_error=RuntimeError("private close detail"),
        )
        transaction.connection = connection
        transaction.finished = False
        primary = RuntimeError("private primary detail")
        transaction.__exit__(type(primary), primary, primary.__traceback__)
        self.assertIsNone(transaction.connection)
        self.assertEqual((connection.rollback_calls, connection.close_calls), (1, 1))

    def test_transaction_normal_exit_reports_cleanup_failure_after_close(self):
        transaction = IdentityPostgresTransaction.__new__(IdentityPostgresTransaction)
        rollback_error = RuntimeError("private rollback detail")
        close_error = RuntimeError("private close detail")
        connection = _FakeConnection(
            rollback_error=rollback_error, close_error=close_error,
        )
        transaction.connection = connection
        transaction.finished = False
        with self.assertRaises(RuntimeError) as caught:
            transaction.__exit__(None, None, None)
        self.assertIs(caught.exception, rollback_error)
        self.assertIsNone(transaction.connection)
        self.assertEqual((connection.rollback_calls, connection.close_calls), (1, 1))


if __name__ == "__main__":
    unittest.main()

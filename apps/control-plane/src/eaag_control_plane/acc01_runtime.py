"""Owner-operated ACC-01 durable demo runtime; no import-time effects or profile fallback.

Secrets are read from explicit files (never argv/environment values/logs).
Bootstrap is interactive and only creates the explicitly configured synthetic
administrator and distinct non-login-used issuer principal. Serving remains on
numeric loopback and requires the task/cluster target attestation.
"""

import argparse
import getpass
import re
import secrets
import sys
from pathlib import Path

from eaag_domain.errors import (
    AuthorizationDenied, ConcurrencyConflict, DependencyUnavailable, DomainError,
    InvalidValue,
)
from eaag_domain.identity import AccountStatus, Principal, SecretText
from eaag_domain.values import (
    ConcurrencyVersion, PrincipalReference, PrincipalType, ResourceName,
)

from eaag_control_plane.acc01_postgresql import create_demo_postgresql_app, role_url
from eaag_control_plane.console_runtime import ProductConsole
from eaag_control_plane.runtime import ExecutionMode, RuntimeConfig

IDENTIFIER = re.compile(r"^[a-z][a-z0-9._-]{0,127}$")
TASK = re.compile(r"^acc01-[a-f0-9]{32}$")
CLUSTER = re.compile(r"^[0-9]+$")
PORT = 8765
DB_PORT = 55489
DATABASE = "eaag_acc01_demo"
ROLES = {
    "identity_password": "eaag_s03_identity",
    "management_password": "eaag_fp005_management",
    "operator_password": "eaag_fp005_operator",
}
RETAINED_CLUSTER = "7720300443366457382"


def _secret(directory, name):
    path = Path(directory) / name
    root = Path(directory).resolve()
    if path.is_symlink() or not path.resolve().is_relative_to(root) or not path.is_file():
        raise AuthorizationDenied("Explicit protected secret file required")
    value = path.read_text("utf-8").strip()
    if not 24 <= len(value) <= 256 or any(c in value for c in "\x00\r\n"):
        raise AuthorizationDenied("Invalid credential file")
    return value


def _url(role, password):
    return role_url(role, password)


def _configuration():
    import os
    task = os.environ.get("NEXUS_DEMO_TASK_ID", "")
    cluster = os.environ.get("NEXUS_DEMO_CLUSTER_ID", "")
    admin = os.environ.get("NEXUS_DEMO_INITIAL_ADMIN", "")
    operator = os.environ.get("NEXUS_DEMO_OPERATOR", "")
    secret_dir = os.environ.get("NEXUS_DEMO_SECRET_DIR", "/run/secrets")
    if (
        TASK.fullmatch(task) is None or CLUSTER.fullmatch(cluster) is None
        or cluster == RETAINED_CLUSTER
        or IDENTIFIER.fullmatch(admin) is None or IDENTIFIER.fullmatch(operator) is None
        or admin == operator
    ):
        raise AuthorizationDenied("Explicit task-owned ACC-01 runtime configuration required")
    if not Path(secret_dir).is_dir() or Path(secret_dir).is_symlink():
        raise AuthorizationDenied("Protected secret directory required")
    return task, cluster, admin, operator, Path(secret_dir)


def _application(console_directory=None):
    task, cluster, admin, operator, secret_dir = _configuration()
    identity_url = _url(ROLES["identity_password"], _secret(secret_dir, "identity_password"))
    management_url = _url(ROLES["management_password"], _secret(secret_dir, "management_password"))
    operator_url = _url(ROLES["operator_password"], _secret(secret_dir, "operator_password"))
    config = RuntimeConfig(ExecutionMode.CONTROLLED_DEVELOPMENT, host="127.0.0.1", port=PORT)
    app = create_demo_postgresql_app(
        config,
        identity_url=identity_url,
        management_url=management_url,
        operator_url=operator_url,
        task_id=task,
        cluster_id=cluster,
        operator=PrincipalReference(operator, PrincipalType.HUMAN_USER),
        initial_administrator=PrincipalReference(admin, PrincipalType.HUMAN_USER),
    )
    if console_directory is not None:
        try:
            wrapped = ProductConsole(app, console_directory)
        except BaseException:
            try:
                app.management_store.close()
            finally:
                app.service.close()
            raise
        return wrapped, app
    return app, app


class _BootstrapDiagnostic(Exception):
    """Safe structured diagnostic; never carries a raw exception or configuration value."""

    code = "ACC01_BOOTSTRAP_FAILED"

    def __init__(self, stage, category, sqlstate=None, *, resource=None, state=None, cleanup=()):
        super().__init__(stage + ":" + category)
        self.stage = stage
        self.category = category
        self.sqlstate = sqlstate
        self.resource = resource
        self.state = state
        self.cleanup = tuple(cleanup)


def _safe_sqlstate(error):
    diagnostic = getattr(error, "diagnostic", None)
    candidates = []
    if isinstance(diagnostic, dict):
        candidates.append(diagnostic.get("sqlstate"))
    for source in (error, getattr(error, "orig", None)):
        if source is not None:
            candidates.append(getattr(source, "sqlstate", None))
    for value in candidates:
        if isinstance(value, str) and re.fullmatch(r"[0-9A-Z]{5}", value):
            return value
    return None


def _safe_category(error):
    if isinstance(error, AuthorizationDenied):
        return "authorization_denied"
    if isinstance(error, DependencyUnavailable):
        return "dependency_unavailable"
    if isinstance(error, InvalidValue):
        return "invalid_input"
    if isinstance(error, ConcurrencyConflict):
        return "conflict"
    if isinstance(error, DomainError):
        return "domain_rejected"
    if isinstance(error, EOFError):
        return "input_closed"
    if isinstance(error, KeyboardInterrupt):
        return "interrupted"
    if isinstance(error, UnicodeError):
        return "invalid_encoding"
    if isinstance(error, OSError):
        return "io_failure"
    return "unexpected_failure"


def _bootstrap_diagnostic(stage, error):
    if isinstance(error, _BootstrapDiagnostic):
        return error
    return _BootstrapDiagnostic(stage, _safe_category(error), _safe_sqlstate(error))


def _safe_token(value):
    return value if isinstance(value, str) and re.fullmatch(r"[a-z][a-z0-9_]*", value) else "unknown"


def _safe_code(value):
    return value if isinstance(value, str) and re.fullmatch(r"[A-Z][A-Z0-9_]*", value) else "unknown"


def _format_state(state):
    if not isinstance(state, dict):
        return "state=unavailable"
    initialized = state.get("identity_initialized")
    administrator = state.get("administrator")
    operator = state.get("operator")
    initialized_text = "true" if initialized is True else "false" if initialized is False else "unknown"
    administrator_text = administrator if administrator in {"present", "absent"} else "unknown"
    operator_text = operator if operator in {"present", "absent"} else "unknown"
    return (
        "state=identity_initialized=" + initialized_text
        + ",administrator=" + administrator_text
        + ",operator=" + operator_text
    )


def format_bootstrap_failure(failure):
    summary = (
        f"ACC-01 command failed closed; code={_safe_code(failure.code)}; "
        f"stage={_safe_token(failure.stage)}; category={_safe_token(failure.category)}"
    )
    if isinstance(failure.sqlstate, str) and re.fullmatch(r"[0-9A-Z]{5}", failure.sqlstate):
        summary += f"; sqlstate={failure.sqlstate}"
    if failure.resource is not None:
        summary += f"; resource={_safe_token(failure.resource)}"
    summary += "; " + _format_state(failure.state)
    for item in failure.cleanup:
        summary += (
            "; secondary=stage=" + _safe_token(item.stage)
            + ",category=" + _safe_token(item.category)
        )
        if item.resource is not None:
            summary += ",resource=" + _safe_token(item.resource)
        if isinstance(item.sqlstate, str) and re.fullmatch(r"[0-9A-Z]{5}", item.sqlstate):
            summary += ",sqlstate=" + item.sqlstate
    return summary


def _state_snapshot(initialized, current_admin, current_operator):
    return {
        "identity_initialized": bool(initialized),
        "administrator": "present" if current_admin is not None else "absent",
        "operator": "present" if current_operator is not None else "absent",
    }


def _print_state(state):
    print(
        "ACC-01 bootstrap state: identity_initialized="
        + ("true" if state["identity_initialized"] else "false")
        + "; administrator=" + state["administrator"]
        + "; operator=" + state["operator"]
    )


def _safe_post_failure_state(app, references):
    if references is None:
        return None
    administrator, issuer_operator = references
    try:
        with app.service.store.begin() as tx:
            initialized = tx.initialized()
            current_admin = tx.principal(administrator.principal_id)
            current_operator = tx.principal(issuer_operator.principal_id)
        return _state_snapshot(initialized, current_admin, current_operator)
    except BaseException:
        return None


def _close_application(app):
    failures = []
    for resource, owner in (
        ("management_store", getattr(app, "management_store", None)),
        ("identity_service", getattr(app, "service", None)),
    ):
        if owner is None or not callable(getattr(owner, "close", None)):
            failures.append(_BootstrapDiagnostic(
                "application_shutdown", "resource_unavailable", resource=resource,
            ))
            continue
        try:
            owner.close()
        except BaseException as error:
            failure = _bootstrap_diagnostic("application_shutdown", error)
            failures.append(_BootstrapDiagnostic(
                "application_shutdown", failure.category, failure.sqlstate, resource=resource,
            ))
    return tuple(failures)


def _read_user_line(prompt, *, secret=False):
    # Docker Desktop Windows TTY input can retain a trailing CR even though
    # Python input/getpass strips LF. Remove terminal line terminators only.
    value = getpass.getpass(prompt) if secret else input(prompt)
    return value.rstrip("\r\n")


def _bootstrap_impl(args, progress):
    from eaag_identity_adapters.controlled import operator_channel

    progress["stage"] = "terminal_check"
    if args.console_directory is not None:
        raise InvalidValue("Bootstrap never serves console assets")
    if not sys.stdin.isatty():
        raise AuthorizationDenied("Interactive terminal required for bootstrap")
    progress["stage"] = "application_init"
    _, app = _application()
    password = confirmation = ""
    references = None
    primary = None
    completed = False
    post_state = None
    cleanup = ()
    try:
        # Fail before prompting if either required database capability is absent.
        progress["stage"] = "identity_readiness"
        if app.service.store.runtime_ready() is not True:
            raise DependencyUnavailable("Durable Identity unavailable")
        progress["stage"] = "management_readiness"
        if app.management_store.runtime_ready() is not True:
            raise DependencyUnavailable("Durable Management unavailable")
        progress["stage"] = "configuration"
        configuration = _configuration()
        administrator = PrincipalReference(configuration[2], PrincipalType.HUMAN_USER)
        issuer_operator = PrincipalReference(configuration[3], PrincipalType.HUMAN_USER)
        references = (administrator, issuer_operator)
        progress["stage"] = "state_inspection"
        with app.service.store.begin() as tx:
            initialized = tx.initialized()
            current_admin = tx.principal(administrator.principal_id)
            current_operator = tx.principal(issuer_operator.principal_id)
        _print_state(_state_snapshot(initialized, current_admin, current_operator))
        progress["stage"] = "state_validation"
        if current_admin is not None and (
            current_admin.reference != administrator or current_admin.status.value != "active"
        ):
            raise AuthorizationDenied("Configured initial administrator mismatch")
        if current_operator is not None and (
            current_operator.reference != issuer_operator
            or current_operator.status.value != "active"
        ):
            raise AuthorizationDenied("Configured issuer principal mismatch")
        if initialized and current_admin is None:
            raise AuthorizationDenied("Initialized Identity lacks configured administrator")
        if not initialized and (current_admin is not None or current_operator is not None):
            raise AuthorizationDenied("Partial bootstrap state requires governed recovery")

        progress["stage"] = "operator_channel"
        with operator_channel():
            service = app.service
            if not initialized:
                progress["stage"] = "principal_id_input"
                principal_id = _read_user_line(
                    "ACC-01 administrator PrincipalId (must match config): ",
                )
                progress["stage"] = "principal_id_validation"
                if principal_id != administrator.principal_id:
                    raise AuthorizationDenied(
                        "Bootstrap principal does not match configured administrator"
                    )
                progress["stage"] = "display_name_input"
                name = _read_user_line("ACC-01 administrator display name: ")
                progress["stage"] = "password_input"
                password = _read_user_line(
                    "Administrator password (15+ characters): ", secret=True,
                )
                progress["stage"] = "password_confirmation"
                confirmation = _read_user_line(
                    "Confirm administrator password: ", secret=True,
                )
                progress["stage"] = "password_validation"
                if password != confirmation:
                    raise InvalidValue("Passwords do not match")
                progress["stage"] = "identity_arm"
                proof = service.arm("bootstrap")
                progress["stage"] = "identity_bootstrap"
                service.bootstrap(
                    proof, administrator.principal_id, ResourceName(name), SecretText(password),
                )
            if current_operator is None:
                # Synthetic non-interactive issuer principal: SQL requires an
                # active distinct human, while the credential is discarded and
                # cannot authenticate interactively. LocalIdentityService expects
                # a typed Principal, not a bare PrincipalReference.
                progress["stage"] = "operator_principal_create"
                operator_principal = Principal(
                    issuer_operator, ResourceName("ACC-01 synthetic issuer principal"),
                    AccountStatus.ACTIVE, ConcurrencyVersion(1),
                )
                service.create_local(
                    operator_principal, SecretText(secrets.token_urlsafe(48)),
                )
        completed = True
    except BaseException as error:
        primary = _bootstrap_diagnostic(progress["stage"], error)
    finally:
        password = confirmation = ""
        if references is not None:
            post_state = _safe_post_failure_state(app, references)
        cleanup = _close_application(app)
    if primary is not None:
        primary.state = post_state
        primary.cleanup = cleanup
        raise primary
    if cleanup:
        first = cleanup[0]
        first.state = post_state
        first.cleanup = cleanup[1:]
        raise first
    if not completed:
        raise _BootstrapDiagnostic(progress["stage"], "unexpected_failure", state=post_state)
    print("ACC-01 durable bootstrap completed; credentials and tokens were not displayed.")
    return 0


def bootstrap(args):
    progress = {"stage": "arguments"}
    try:
        return _bootstrap_impl(args, progress)
    except _BootstrapDiagnostic:
        raise
    except BaseException as error:
        raise _bootstrap_diagnostic(progress["stage"], error) from None


def serve(args):
    directory = args.console_directory or "/opt/nexus/console"
    wrapped, app = _application(directory)
    import uvicorn
    try:
        uvicorn.run(
            wrapped, host="127.0.0.1", port=PORT, loop="asyncio", http="h11", ws="none",
            lifespan="on", workers=1, proxy_headers=False, server_header=False,
            access_log=False, limit_concurrency=32, timeout_keep_alive=5,
            timeout_graceful_shutdown=10, h11_max_incomplete_event_size=16384,
        )
    finally:
        # Lifespan normally closes both stores; explicit close is idempotent
        # for startup failures before lifespan enters.
        try:
            app.management_store.close()
        finally:
            app.service.close()
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description="ORACLE NEXUS ACC-01 durable demo")
    sub = parser.add_subparsers(dest="command", required=True)
    b = sub.add_parser("bootstrap", help="Interactive fresh-install bootstrap")
    b.add_argument("--console-directory", help=argparse.SUPPRESS)
    s = sub.add_parser("serve", help="Same-origin loopback console and management API")
    s.add_argument("--console-directory", default="/opt/nexus/console")
    args = parser.parse_args(argv)
    try:
        return bootstrap(args) if args.command == "bootstrap" else serve(args)
    except _BootstrapDiagnostic as failure:
        print(format_bootstrap_failure(failure), file=sys.stderr)
        return 1
    except (AuthorizationDenied, DependencyUnavailable, InvalidValue):
        print("ACC-01 command failed closed; no configuration or credential details emitted.", file=sys.stderr)
        return 1
    except Exception:
        print("ACC-01 command failed closed; no configuration or credential details emitted.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

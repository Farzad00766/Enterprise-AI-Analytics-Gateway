"""H08/015 offline precedence, diagnostics and PostgreSQL behavior harness.

No Docker, live PostgreSQL, SQL execution against a server, migration apply,
credential, preserved target or browser action is performed. The harness uses
the production application/PostgreSQL adapter classes over a synthetic,
contract-faithful SQL function boundary and a closed offline state machine.
"""

import copy
import hashlib
import json
import shutil
import subprocess
import sys
import unittest
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from eaag_application.identity.management import IdentityCommand, IdentityManagement
from eaag_application.identity.service import PasswordPolicy
from eaag_control_plane import iam_runtime
from eaag_domain.errors import (
    AuthorizationDenied,
    ConcurrencyConflict,
    DependencyUnavailable,
    InvalidValue,
    InvariantViolation,
    MissingReference,
)
from eaag_domain.governance import Scope
from eaag_domain.identity import IdentityPreferences, SecretText
from eaag_domain.values import (
    BusinessTimezone,
    ConcurrencyVersion,
    OrganizationId,
    ResourceName,
    WorkspaceId,
)
from eaag_identity_adapters.security import Argon2Passwords, OpaqueTokens
from eaag_persistence.acc01_diagnostics import safe_sqlstate
from eaag_persistence.iam_postgresql import PostgreSQLIdentityManagementStore
from eaag_persistence.repositories import database_call
from eaag_policy_engine.reference import ReferenceEvaluator
from sqlalchemy import URL
from sqlalchemy.exc import DBAPIError, IntegrityError, SQLAlchemyError

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import iam_p01_authorization_contracts as authorization_contracts  # noqa: E402
import iam_p01_authorization_successor as authorization_successor  # noqa: E402
import iam_p01_permission_successor as permission_successor  # noqa: E402
from iam_p01_pg_diagnostics import (  # noqa: E402
    SCHEMA_VERSION,
    PostgreSQLValidationDiagnostics,
    write_diagnostics_file,
)
from isolated_validation import ValidationRejected, plan  # noqa: E402

SQL_006 = ROOT / "deployments/local/acc01/migrations/acc01_006_iam_p01_primitives.sql"
SQL_008 = ROOT / "deployments/local/acc01/migrations/acc01_008_iam_p01_authorization_closure.sql"
H08_014_ARCHIVE = ROOT / "docs/acc01-iam-p01-h08-014-source-delta.json"
H08_014_CANDIDATE = "86fe0bad6a18e2756d4125712fd556a27ef92d5aae02d9ade419e25000f090d2"
FAILED_H08_014_RUN = "nexus-val-74e789dd49884f4e964a03cb81fe2ac6"
FROZEN_006 = "62eb5dc2be0b02fa2c17438c54625f7004de94814e56d451774934afb38407f1"
CORRECTED_PREFERENCES = (
    "OR (p_command->'preferences') - ARRAY['locale','timezone'] <> '{}'::jsonb"
)
DEFECTIVE_PREFERENCES = (
    "OR p_command->'preferences' - ARRAY['locale','timezone'] <> '{}'::jsonb"
)
PWSH = shutil.which("pwsh")
HARNESS = ROOT / "tests/identity/iam_p01_h08_013_orchestration_harness.ps1"
HARNESS_PASSWORD = "validation-password-long-enough"
PLATFORM_PERMISSIONS = frozenset({
    "identity.list", "identity.read", "identity.create", "identity.update",
    "identity.suspend", "identity.reactivate", "identity.sessions.read",
    "identity.sessions.revoke", "identity.activity.read",
})
ORG_PERMISSIONS = frozenset({
    "membership.manage", "organization.identity.list", "organization.identity.read",
    "organization.identity.activity.read",
})
WORKSPACE_PERMISSIONS = frozenset({"workspace.membership.manage", "workspace.read"})


class SyntheticDriverError(Exception):
    """Synthetic driver error with structural fields only; never a real driver."""

    def __init__(self, sqlstate, message="synthetic driver message secret"):
        super().__init__(message)
        self.sqlstate = sqlstate
        self.diag = SimpleNamespace(
            sqlstate=sqlstate,
            message_primary=message,
            context="",
            schema_name=None,
            table_name=None,
            constraint_name=None,
        )


def synthetic_dbapi_error(sqlstate, message="synthetic raw-secret-message"):
    return DBAPIError(
        "SELECT synthetic_secret_sql FROM secret_table",
        {"secret": "synthetic-param-secret"},
        SyntheticDriverError(sqlstate, message),
        True,
    )


def synthetic_integrity_error(sqlstate, message="synthetic integrity secret"):
    return IntegrityError(
        "UPDATE secret_table SET value='synthetic_secret_sql'",
        {"secret": "synthetic-param-secret"},
        SyntheticDriverError(sqlstate, message),
    )


class FixedClock:
    def __init__(self, now):
        self._now = now

    def now(self):
        return self._now


@dataclass
class HarnessIdentityService:
    passwords: Argon2Passwords
    tokens: OpaqueTokens
    policy: PasswordPolicy
    clock: FixedClock


class SyntheticVerifier:
    """Synthetic IAM target envelope verifier; records wiring without I/O."""

    def __init__(self):
        self.require_endpoint_urls = []
        self.verify_connections = []

    def require_iam_endpoint(self, url):
        if (
            url.drivername != "postgresql+psycopg"
            or url.host != "127.0.0.1"
            or url.username != "eaag_fp005_management"
            or url.query
        ):
            raise AssertionError("Synthetic management endpoint contract mismatch")
        self.require_endpoint_urls.append(url)

    def verify_iam_on(self, connection):
        if not getattr(connection, "synthetic_iam_envelope", False):
            raise AssertionError("Synthetic IAM envelope unavailable")
        if connection.username != "eaag_fp005_management":
            raise AssertionError("Synthetic IAM role mismatch")
        self.verify_connections.append(connection)


class SyntheticResult:
    def __init__(self, *, scalar=None, mapping=None):
        self._scalar = scalar
        self._mapping = mapping

    def mappings(self):
        return self

    def one_or_none(self):
        return self._mapping

    def one(self):
        if self._mapping is None:
            raise AssertionError("Synthetic expected row missing")
        return self._mapping

    def scalar_one(self):
        return self._scalar

    def scalar(self):
        return self._scalar


def _session_live(session, now):
    return (
        session is not None
        and not session["revoked"]
        and session["issued_at"] <= now < session["expires_at"]
        and session["idle_expires_at"] > now
    )


class SyntheticDatabase:
    """Contract-faithful closed model of the IAM SQL function boundary."""

    def __init__(self, state, tokens, now):
        self.state = state
        self.tokens = tokens
        self.now = now
        self.executed = []
        self.connections = []
        self.fail_next_execute = None
        self.fail_audit = False
        self.fail_commit = None
        self.disposed = False

    def connect(self):
        connection = SyntheticConnection(self)
        self.connections.append(connection)
        return connection

    def dispose(self):
        self.disposed = True


class SyntheticEngine:
    def __init__(self, database):
        self.database = database
        self.disposed = False
        self.url = URL.create(
            "postgresql+psycopg",
            username="eaag_fp005_management",
            host="127.0.0.1",
            port=5432,
            database="nexus_val_" + "a" * 32,
        )

    def connect(self):
        return self.database.connect()

    def dispose(self):
        self.disposed = True
        self.database.dispose()


class SyntheticConnection:
    username = "eaag_fp005_management"
    synthetic_iam_envelope = True

    def __init__(self, database):
        self.database = database
        self._pending = None
        self._active = False
        self._committed = False
        self._closed = False
        self.isolation_level = None
        self.commit_calls = 0
        self.rollback_calls = 0
        self.effective_commits = 0
        self.effective_rollbacks = 0
        self.statements = []

    def __enter__(self):
        return self

    def __exit__(self, *error):
        if self._active and not self._committed:
            self.rollback()
        self.close()
        return False

    def execution_options(self, **options):
        self.isolation_level = options.get("isolation_level", self.isolation_level)
        return self

    def begin(self):
        if self._active:
            raise AssertionError("Synthetic nested transaction")
        self._active = True
        self._committed = False
        self._pending = copy.deepcopy(self.database.state)

        def commit():
            self.commit()

        def rollback():
            self.rollback()

        return SimpleNamespace(commit=commit, rollback=rollback)

    def in_transaction(self):
        return self._active

    def _state(self):
        if self._active and self._pending is not None:
            return self._pending
        return self.database.state

    def commit(self):
        self.commit_calls += 1
        if not self._active:
            raise AssertionError("Synthetic commit without transaction")
        if self.database.fail_commit is not None:
            failure = self.database.fail_commit
            raise failure() if callable(failure) else failure
        self.database.state = copy.deepcopy(self._pending)
        self._pending = None
        self._active = False
        self._committed = True
        self.effective_commits += 1

    def rollback(self):
        self.rollback_calls += 1
        if self._active and not self._committed:
            self._pending = None
            self._active = False
            self.effective_rollbacks += 1

    def close(self):
        if self._closed:
            return
        if self._active and not self._committed:
            self.rollback()
        self._closed = True

    def execute(self, statement, parameters=None):
        sql = getattr(statement, "text", None)
        if not isinstance(sql, str):
            sql = str(statement)
        params = dict(parameters or {})
        self.statements.append(sql)
        if sql.startswith("SET LOCAL") or "pg_advisory_xact_lock" in sql:
            return SyntheticResult()
        if not self._active:
            raise AssertionError("Synthetic SQL executed outside a transaction")
        state = self._state()
        if "identity.iam_p01_authenticate" in sql:
            return SyntheticResult(mapping=self._authenticate(state, params["digest"]))
        if "governance.iam_p01_facts" in sql:
            return SyntheticResult(scalar=self._facts(state, params))
        if "identity.iam_p01_receipt" in sql:
            return SyntheticResult(scalar=self._receipt(state, params))
        if "identity.iam_p01_read" in sql:
            return SyntheticResult(scalar=self._read(state, params))
        if "governance.iam_p01_execute" in sql:
            self.database.executed.append((sql, params))
            return SyntheticResult(scalar=self._execute(state, params))
        raise AssertionError("Unexpected synthetic SQL statement")

    def _authenticate(self, state, digest):
        session = state["sessions"].get(digest)
        if not _session_live(session, self.database.now):
            return None
        principal = state["principals"].get(session["principal_id"])
        credential = state["credentials"].get(session["principal_id"])
        if (
            principal is None
            or principal["status"] != "active"
            or principal["principal_type"] != "human-user"
            or credential is None
            or credential["revoked"]
            or session["credential_version"] != credential["version"]
            or session["audience"] != "eaag-isolated"
            or session["issuer"] != "eaag-local-isolated"
        ):
            return None
        return {
            "actor_id": principal["principal_id"],
            "display_name": principal["display_name"],
            "account_status": principal["status"],
            "account_version": principal["version"],
            "locale": principal["locale"],
            "business_timezone": principal["business_timezone"],
            "session_id": session["session_id"],
            "session_issuer": session["issuer"],
            "authenticated_at": session["issued_at"],
            "expires_at": session["expires_at"],
            "idle_expires_at": session["idle_expires_at"],
        }

    def _actor(self, state, digest):
        row = self._authenticate(state, digest)
        return row["actor_id"] if row is not None else None

    def _has_permission(self, state, actor, org, workspace, action):
        if actor is None or org is None:
            if org is None and workspace is not None:
                return False
            return org is None and action in state["platform_permissions"].get(actor, set())
        if action not in ORG_PERMISSIONS | WORKSPACE_PERMISSIONS:
            return False
        membership = state["org_memberships"].get((org, actor))
        organization = state["organizations"].get(org)
        if (
            membership is None
            or membership["status"] != "active"
            or organization is None
            or organization["status"] != "active"
        ):
            return False
        if workspace is None:
            return (
                action not in WORKSPACE_PERMISSIONS
                and action in state["org_permissions"].get((org, actor), set())
            )
        workspace_member = state["workspace_memberships"].get((org, workspace, actor))
        workspace_row = state["workspaces"].get((org, workspace))
        return (
            action in WORKSPACE_PERMISSIONS
            and workspace_row is not None
            and workspace_member is not None
            and workspace_member["status"] == "active"
            and action in state["workspace_permissions"].get((org, workspace, actor), set())
        )

    def _facts(self, state, params):
        actor = self._actor(state, params["digest"])
        if actor is None:
            raise synthetic_dbapi_error("42501", "IAM authentication unavailable")
        org, workspace = params.get("org"), params.get("ws")
        if org is None:
            if workspace is not None:
                raise synthetic_dbapi_error("23514", "invalid IAM facts scope")
            permissions = sorted(state["platform_permissions"].get(actor, set()))
            return {
                "permissions": permissions,
                "memberships": [],
                "organizationActive": True,
                "workspaceActive": True,
                "membershipsActive": True,
            }
        organization = state["organizations"].get(org)
        membership = state["org_memberships"].get((org, actor))
        organization_active = organization is not None and organization["status"] == "active"
        membership_active = (
            organization_active
            and membership is not None
            and membership["status"] == "active"
        )
        permissions = []
        if membership_active:
            candidates = ORG_PERMISSIONS if workspace is None else WORKSPACE_PERMISSIONS
            permissions = sorted(
                action for action in candidates
                if self._has_permission(state, actor, org, workspace, action)
            )
        memberships = []
        workspace_member = None
        if membership_active:
            memberships.append(membership["version"])
            if workspace is not None:
                workspace_member = state["workspace_memberships"].get((org, workspace, actor))
                workspace_row = state["workspaces"].get((org, workspace))
                if (
                    workspace_member is not None
                    and workspace_row is not None
                    and workspace_member["status"] == "active"
                ):
                    memberships.append(workspace_member["version"])
        return {
            "permissions": permissions,
            "memberships": memberships,
            "organizationActive": organization_active,
            "workspaceActive": membership_active
            and (workspace is None or workspace_member is not None),
            "membershipsActive": membership_active,
        }

    @staticmethod
    def _scope(org, workspace):
        if org is None:
            return {"type": "platform"}
        if workspace is None:
            return {"type": "organization", "organizationId": org}
        return {"type": "workspace", "organizationId": org, "workspaceId": workspace}

    def _receipt(self, state, params):
        actor = self._actor(state, params["digest"])
        if actor is None:
            raise synthetic_dbapi_error("42501", "IAM receipt unavailable")
        action = params.get("action")
        org, workspace = params.get("org"), params.get("ws")
        if not self._has_permission(state, actor, org, workspace, action):
            raise synthetic_dbapi_error("42501", "IAM receipt unavailable")
        receipt = state["receipts"].get((actor, params["operation"]))
        if receipt is None or receipt["scope"] != self._scope(org, workspace):
            return None
        return receipt if receipt["action"] == action else None

    def _read(self, state, params):
        actor = self._actor(state, params["digest"])
        org, workspace = params.get("org"), params.get("ws")
        target, kind = params["target"], params["kind"]
        if actor is None:
            raise synthetic_dbapi_error("42501", "Scoped identity unavailable")
        principal = state["principals"].get(target)
        if principal is None or principal["principal_type"] != "human-user":
            raise synthetic_dbapi_error("42501", "identity unavailable")
        if kind == "identity.read":
            permission = "identity.read" if org is None else "organization.identity.read"
            if not self._has_permission(state, actor, org, None, permission):
                raise synthetic_dbapi_error("42501", "Scoped identity unavailable")
            membership = state["org_memberships"].get((org, target)) if org else None
            if org is not None and membership is None:
                raise synthetic_dbapi_error("42501", "Scoped identity unavailable")
            return {
                "principalId": principal["principal_id"],
                "displayName": principal["display_name"],
                "identityStatus": principal["status"],
                "version": principal["version"],
                "membershipStatus": membership["status"] if membership else None,
                "membershipVersion": membership["version"] if membership else None,
                "scope": self._scope(org, None),
                "preferences": {
                    "locale": principal["locale"],
                    "timezone": principal["business_timezone"],
                },
            }
        if kind == "identity.activity.read":
            if workspace is not None:
                raise synthetic_dbapi_error("23514", "invalid activity scope")
            permission = "identity.activity.read" if org is None else (
                "organization.identity.activity.read"
            )
            if not self._has_permission(state, actor, org, None, permission):
                raise synthetic_dbapi_error("42501", "Scoped identity unavailable")
            items = []
            for event in reversed(state["audit_events"]):
                event_scope = event["scope"]
                if org is None:
                    matches_scope = event_scope == {"type": "platform"}
                else:
                    matches_scope = (
                        event_scope.get("type") == "organization"
                        and event_scope.get("organizationId") == org
                    )
                if (
                    matches_scope
                    and event.get("resourceId") == target
                ):
                    items.append({
                        "auditEventId": event["auditEventId"],
                        "occurredAt": event["occurredAt"],
                        "action": event["action"],
                        "outcome": event["outcome"],
                        "scope": event_scope,
                    })
            return {"items": items}
        if kind == "identity.sessions.read":
            if org is not None or workspace is not None:
                raise synthetic_dbapi_error("23514", "identity sessions require platform scope")
            if not self._has_permission(state, actor, None, None, "identity.sessions.read"):
                raise synthetic_dbapi_error("42501", "Scoped identity unavailable")
            items = []
            credential = state["credentials"].get(target)
            for session in state["sessions"].values():
                if session["principal_id"] != target:
                    continue
                live = (
                    _session_live(session, self.database.now)
                    and not session["revoked"]
                    and credential is not None
                    and not credential["revoked"]
                    and session["credential_version"] == credential["version"]
                    and principal["status"] == "active"
                )
                items.append({
                    "sessionId": session["session_id"],
                    "issuedAt": session["issued_at"].isoformat(),
                    "expiresAt": session["expires_at"].isoformat(),
                    "idleExpiresAt": session["idle_expires_at"].isoformat(),
                    "revoked": session["revoked"],
                    "version": 2 if session["revoked"] else 1,
                    "live": live,
                })
            items.sort(key=lambda row: row["sessionId"])
            return {"items": items}
        if kind == "membership.read":
            if org is None:
                raise synthetic_dbapi_error("23514", "membership scope required")
            permission = "membership.manage" if workspace is None else (
                "workspace.membership.manage"
            )
            if not self._has_permission(state, actor, org, workspace, permission):
                raise synthetic_dbapi_error("42501", "Scoped identity unavailable")
            membership = state["org_memberships"].get((org, target))
            if membership is None:
                raise synthetic_dbapi_error("42501", "membership unavailable")
            items = [{
                "scope": self._scope(org, None),
                "status": membership["status"], "version": membership["version"],
            }]
            for (member_org, ws, principal_id), row in sorted(
                state["workspace_memberships"].items(),
                key=lambda item: item[0][1],
            ):
                if member_org != org or principal_id != target:
                    continue
                if workspace is not None and ws != workspace:
                    continue
                if not self._has_permission(
                    state, actor, org, ws, "workspace.membership.manage",
                ):
                    continue
                effective = (
                    row["status"] == "active"
                    and membership["status"] == "active"
                    and principal["status"] == "active"
                    and self._workspace_effective(state, org, ws)
                )
                items.append({
                    "scope": self._scope(org, ws),
                    "status": row["status"], "version": row["version"],
                    "effectiveEligible": effective,
                })
            return {"items": items}
        raise synthetic_dbapi_error("23514", "invalid identity read")

    @staticmethod
    def _workspace_effective(state, org, workspace):
        row = state["workspaces"].get((org, workspace))
        if row is None or row["status"] != "active":
            return False
        parent = row.get("parent")
        if parent is None:
            return True
        return SyntheticConnection._workspace_effective(state, org, parent)

    @staticmethod
    def _valid_timezone(value):
        if not isinstance(value, str) or not 1 <= len(value) <= 512:
            return False
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError):
            return False
        return True

    def _validate_preferences(self, command):
        if "preferences" not in command:
            return "en", "UTC"
        preferences = command["preferences"]
        if type(preferences) is not dict:
            raise synthetic_dbapi_error("23514", "invalid IAM regional preferences")
        if set(preferences) - {"locale", "timezone"}:
            raise synthetic_dbapi_error("23514", "invalid IAM regional preferences")
        locale = preferences.get("locale")
        timezone = preferences.get("timezone")
        if locale not in {"en", "fa"} or not self._valid_timezone(timezone):
            raise synthetic_dbapi_error("23514", "invalid IAM regional preferences")
        return locale, timezone

    def _execute(self, state, params):
        if self.database.fail_next_execute is not None:
            failure = self.database.fail_next_execute
            self.database.fail_next_execute = None
            raise failure() if callable(failure) else failure
        raw_command = params.get("command")
        raw_receipt = params.get("receipt")
        raw_audit = params.get("audit")
        command = json.loads(raw_command) if raw_command is not None else None
        receipt = json.loads(raw_receipt) if raw_receipt is not None else None
        audit = json.loads(raw_audit)
        digest = params.get("digest")
        actor = self._actor(state, digest)
        if actor is None:
            raise synthetic_dbapi_error("42501", "IAM authentication required")
        if command is None:
            if receipt is not None:
                raise synthetic_dbapi_error("23514", "unexpected IAM receipt")
            self._append_audit(state, audit, actor)
            return True
        if type(command) is not dict or type(receipt) is not dict or type(audit) is not dict:
            raise synthetic_dbapi_error("23514", "invalid IAM command/receipt/Audit binding")
        allowed_keys = {
            "operationId", "action", "scope", "principalId", "expectedVersion",
            "displayName", "sessionId", "preferences",
        }
        if set(command) - allowed_keys or not {
            "operationId", "action", "scope", "principalId",
        } <= set(command):
            raise synthetic_dbapi_error("23514", "invalid IAM command fields")
        action = command["action"]
        scope = command["scope"]
        operation_id = command["operationId"]
        target = command["principalId"]
        expected_scope = self._scope(
            scope.get("organizationId") if type(scope) is dict else None,
            scope.get("workspaceId") if type(scope) is dict else None,
        )
        if type(scope) is not dict or scope != expected_scope:
            raise synthetic_dbapi_error("23514", "invalid IAM scope")
        if receipt.get("operationId") != operation_id:
            raise synthetic_dbapi_error("23514", "IAM receipt binding mismatch")
        if (
            receipt.get("action") != action
            or receipt.get("scope") != scope
            or receipt.get("principalId") != target
            or receipt.get("outcome") != "committed"
            or not isinstance(receipt.get("fingerprint"), str)
            or len(receipt["fingerprint"]) != 64
            or type(receipt.get("version")) is not int
            or receipt["version"] < 1
        ):
            raise synthetic_dbapi_error("23514", "IAM receipt binding mismatch")
        if (
            audit.get("action") != action
            or audit.get("outcome") != "succeeded"
            or audit.get("scope") != scope
            or audit.get("resource") != target
            or audit.get("principal") != actor
            or audit.get("kind") != "principal"
        ):
            raise synthetic_dbapi_error("23514", "IAM Audit binding mismatch")
        if action not in {
            "identity.create", "identity.update", "identity.suspend",
            "identity.reactivate", "identity.sessions.revoke", "membership.add",
            "membership.suspend", "membership.reactivate", "membership.revoke",
        }:
            raise synthetic_dbapi_error("23514", "unsupported IAM operation")
        scope_kind = scope["type"]
        org = scope.get("organizationId")
        workspace = scope.get("workspaceId")
        if action.startswith("identity.") and scope_kind != "platform":
            raise synthetic_dbapi_error("23514", "IAM action scope mismatch")
        if action.startswith("membership.") and scope_kind == "platform":
            raise synthetic_dbapi_error("23514", "IAM action scope mismatch")
        expected_version = command.get("expectedVersion")
        if action in {"identity.create", "membership.add"}:
            if "expectedVersion" in command:
                raise synthetic_dbapi_error("23514", "creation does not accept expected revision")
        elif type(expected_version) is not int or expected_version < 1:
            raise synthetic_dbapi_error("23514", "expected IAM revision required")
        if action in {"identity.create", "identity.update"}:
            display_name = command.get("displayName")
            if type(display_name) is not str or not 1 <= len(display_name) <= 512:
                raise synthetic_dbapi_error("23514", "supported IAM display name required")
            locale, timezone = self._validate_preferences(command)
        else:
            if "displayName" in command or "preferences" in command:
                raise synthetic_dbapi_error("23514", "unexpected IAM profile fields")
        if action == "identity.create":
            verifier = params.get("verifier")
            if (
                not isinstance(verifier, str)
                or len(verifier) > 512
                or not verifier.startswith("$argon2id$")
                or "sessionId" in command
            ):
                raise synthetic_dbapi_error("23514", "invalid local credential provisioning")
        elif params.get("verifier") is not None:
            raise synthetic_dbapi_error("23514", "unexpected IAM credential field")
        if action == "identity.sessions.revoke":
            if (
                not isinstance(command.get("sessionId"), str)
                or "displayName" in command or "preferences" in command
            ):
                raise synthetic_dbapi_error("23514", "invalid session revocation")
        elif "sessionId" in command:
            raise synthetic_dbapi_error("23514", "unexpected IAM session field")
        permission_name = None
        if scope_kind == "platform":
            permission_name = action
            if not self._has_permission(state, actor, None, None, permission_name):
                raise synthetic_dbapi_error("42501", "IAM operation unavailable")
        else:
            if action.startswith("membership."):
                if scope_kind == "organization":
                    permission_name = "membership.manage"
                else:
                    permission_name = "workspace.membership.manage"
                if not self._has_permission(state, actor, org, workspace, permission_name):
                    raise synthetic_dbapi_error("42501", "IAM operation unavailable")
                if action == "membership.add" and scope_kind == "workspace":
                    if not self._has_permission(
                        state, actor, org, None, "membership.manage",
                    ):
                        raise synthetic_dbapi_error("42501", "IAM operation unavailable")
            else:
                raise synthetic_dbapi_error("23514", "IAM action scope mismatch")
        if (actor, operation_id) in state["receipts"]:
            raise synthetic_dbapi_error("23505", "IAM operation key already used")
        new_version = self._apply_mutation(
            state, params, command, action, scope_kind, org, workspace, target,
            actor, expected_version, display_name if action in {
                "identity.create", "identity.update",
            } else None,
            (locale, timezone) if action in {"identity.create", "identity.update"} else None,
        )
        if receipt["version"] != new_version:
            raise synthetic_dbapi_error("23514", "IAM receipt revision mismatch")
        state["receipts"][(actor, operation_id)] = copy.deepcopy(receipt)
        if self.database.fail_audit:
            raise synthetic_dbapi_error("53000", "IAM Audit queue capacity exhausted")
        self._append_audit(state, audit, actor)
        return True

    def _apply_mutation(
        self, state, params, command, action, scope_kind, org, workspace, target,
        actor, expected_version, display_name, preferences,
    ):
        principals = state["principals"]
        if action == "identity.create":
            if target in principals:
                raise synthetic_dbapi_error("23505", "IAM identity already exists")
            principals[target] = {
                "principal_id": target, "principal_type": "human-user",
                "display_name": display_name, "status": "active", "version": 1,
                "locale": preferences[0], "business_timezone": preferences[1],
            }
            state["credentials"][target] = {
                "verifier": params.get("verifier"), "version": 1, "revoked": False,
            }
            return 1
        if action == "identity.update":
            principal = principals.get(target)
            if principal is None or principal["principal_type"] != "human-user":
                raise synthetic_dbapi_error("42501", "IAM identity unavailable")
            if principal["version"] != expected_version:
                raise synthetic_dbapi_error("40001", "IAM revision conflict")
            if (
                principal["display_name"] == display_name
                and principal["locale"] == preferences[0]
                and principal["business_timezone"] == preferences[1]
            ):
                raise synthetic_dbapi_error("23514", "IAM profile unchanged")
            principal["display_name"] = display_name
            principal["locale"], principal["business_timezone"] = preferences
            principal["version"] += 1
            return principal["version"]
        if action == "identity.suspend":
            if target == actor:
                raise synthetic_dbapi_error("42501", "IAM self lockout denied")
            principal = principals.get(target)
            if principal is None or principal["principal_type"] != "human-user":
                raise synthetic_dbapi_error("42501", "IAM identity unavailable")
            if principal["version"] != expected_version:
                raise synthetic_dbapi_error("40001", "IAM identity revision conflict")
            if principal["status"] != "active":
                raise synthetic_dbapi_error("23514", "invalid IAM lifecycle transition")
            principal["status"] = "disabled"
            principal["version"] += 1
            for session in state["sessions"].values():
                if session["principal_id"] == target:
                    session["revoked"] = True
            return principal["version"]
        if action == "identity.reactivate":
            principal = principals.get(target)
            if principal is None or principal["principal_type"] != "human-user":
                raise synthetic_dbapi_error("42501", "IAM identity unavailable")
            if principal["version"] != expected_version:
                raise synthetic_dbapi_error("40001", "IAM identity revision conflict")
            if principal["status"] != "disabled":
                raise synthetic_dbapi_error("23514", "invalid IAM lifecycle transition")
            principal["status"] = "active"
            principal["version"] += 1
            return principal["version"]
        if action == "identity.sessions.revoke":
            session_id = command.get("sessionId")
            matches = [
                session for session in state["sessions"].values()
                if session["principal_id"] == target
                and session["session_id"] == session_id
            ]
            if not matches:
                raise synthetic_dbapi_error("42501", "IAM session unavailable")
            session = matches[0]
            current = 2 if session["revoked"] else 1
            if session["revoked"] and expected_version == 2:
                return 2
            if not session["revoked"] and expected_version == 1:
                session["revoked"] = True
                session["version"] = 2
                return 2
            raise synthetic_dbapi_error("40001", "IAM session revision conflict")
        if action == "membership.add":
            target_principal = principals.get(target)
            if (
                target_principal is None
                or target_principal["principal_type"] != "human-user"
                or target_principal["status"] != "active"
            ):
                raise synthetic_dbapi_error("42501", "eligible IAM subject unavailable")
            if scope_kind == "organization":
                organization = state["organizations"].get(org)
                if organization is None or organization["status"] != "active":
                    raise synthetic_dbapi_error("42501", "organization unavailable")
                key = (org, target)
                if key in state["org_memberships"]:
                    raise synthetic_dbapi_error("23505", "IAM membership already exists")
                admission = (actor, org, target)
                if not state["admissions"].get(admission):
                    raise synthetic_dbapi_error("42501", "approved IAM subject admission required")
                state["admissions"][admission] = False
                state["org_memberships"][key] = {"status": "active", "version": 1}
                return 1
            if not self._workspace_effective(state, org, workspace):
                raise synthetic_dbapi_error("42501", "workspace unavailable")
            parent = state["org_memberships"].get((org, target))
            if parent is None or parent["status"] != "active":
                raise synthetic_dbapi_error("42501", "active organization membership required")
            key = (org, workspace, target)
            if key in state["workspace_memberships"]:
                raise synthetic_dbapi_error("23505", "IAM workspace membership already exists")
            state["workspace_memberships"][key] = {"status": "active", "version": 1}
            return 1
        if action in {"membership.suspend", "membership.reactivate", "membership.revoke"}:
            if action in {"membership.suspend", "membership.revoke"} and target == actor:
                raise synthetic_dbapi_error("42501", "IAM self lockout denied")
            if scope_kind == "organization":
                key = (org, target)
                memberships = state["org_memberships"]
            else:
                key = (org, workspace, target)
                memberships = state["workspace_memberships"]
            current = memberships.get(key)
            if current is None:
                raise synthetic_dbapi_error("42501", "IAM membership unavailable")
            if current["version"] != expected_version:
                raise synthetic_dbapi_error("40001", "IAM revision conflict")
            if action == "membership.suspend" and current["status"] == "active":
                next_status = "suspended"
            elif action == "membership.reactivate" and current["status"] == "suspended":
                next_status = "active"
            elif action == "membership.revoke" and current["status"] in {"active", "suspended"}:
                next_status = "revoked"
            else:
                raise synthetic_dbapi_error("23514", "invalid IAM membership transition")
            current["status"] = next_status
            current["version"] += 1
            return current["version"]
        raise synthetic_dbapi_error("23514", "unsupported IAM operation")

    @staticmethod
    def _append_audit(state, audit, actor):
        state["audit_events"].append({
            "auditEventId": audit.get("id"),
            "occurredAt": audit.get("occurred"),
            "action": audit.get("action"),
            "outcome": audit.get("outcome"),
            "scope": audit.get("scope"),
            "resourceId": audit.get("resource"),
            "resourceKind": audit.get("kind"),
            "principalId": audit.get("principal"),
        })


def harness_state(now):
    actor = "p01-actor"
    return {
        "principals": {
            actor: {
                "principal_id": actor, "principal_type": "human-user",
                "display_name": "Harness Actor", "status": "active", "version": 1,
                "locale": "en", "business_timezone": "UTC",
            },
        },
        "credentials": {actor: {"verifier": "$argon2id$synthetic", "version": 1, "revoked": False}},
        "sessions": {},
        "receipts": {},
        "audit_events": [],
        "platform_permissions": {actor: set(PLATFORM_PERMISSIONS)},
        "organizations": {
            "org-a": {"status": "active"},
            "foreign-org": {"status": "active"},
        },
        "workspaces": {
            ("org-a", "ws-a"): {"status": "active", "parent": None},
            ("foreign-org", "foreign-ws"): {"status": "active", "parent": None},
        },
        "org_memberships": {("org-a", actor): {"status": "active", "version": 1}},
        "workspace_memberships": {
            ("org-a", "ws-a", actor): {"status": "active", "version": 1},
        },
        "org_permissions": {("org-a", actor): set(ORG_PERMISSIONS)},
        "workspace_permissions": {
            ("org-a", "ws-a", actor): set(WORKSPACE_PERMISSIONS),
        },
        "admissions": {},
    }


class Harness:
    def __init__(self):
        self.now = datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC)
        self.clock = FixedClock(self.now)
        self.tokens = OpaqueTokens()
        self.passwords = Argon2Passwords()
        self.policy = PasswordPolicy(frozenset({"blocked-synthetic-password"}))
        self.state = harness_state(self.now)
        self.database = SyntheticDatabase(self.state, self.tokens, self.now)
        self.engine = SyntheticEngine(self.database)
        self.verifier = SyntheticVerifier()
        self.service = HarnessIdentityService(
            self.passwords, self.tokens, self.policy, self.clock,
        )
        self.store = PostgreSQLIdentityManagementStore(
            self.service, ReferenceEvaluator(), self.tokens, self.clock,
            engine=self.engine, verifier=self.verifier,
        )
        self.iam = IdentityManagement(self.store, self.service)
        self.token = self.tokens.new()
        digest = self.tokens.digest(self.token)
        self.database.state["sessions"][digest] = {
            "session_id": "harness-actor-session",
            "principal_id": "p01-actor",
            "credential_version": 1,
            "issuer": "eaag-local-isolated",
            "audience": "eaag-isolated",
            "issued_at": self.now - timedelta(minutes=1),
            "expires_at": self.now + timedelta(hours=1),
            "idle_expires_at": self.now + timedelta(minutes=30),
            "revoked": False,
            "version": 1,
        }

    def add_session(self, principal_id, session_id):
        token = self.tokens.new()
        digest = self.tokens.digest(token)
        self.database.state["sessions"][digest] = {
            "session_id": session_id, "principal_id": principal_id,
            "credential_version": 1, "issuer": "eaag-local-isolated",
            "audience": "eaag-isolated", "issued_at": self.now - timedelta(minutes=1),
            "expires_at": self.now + timedelta(hours=1),
            "idle_expires_at": self.now + timedelta(minutes=30),
            "revoked": False, "version": 1,
        }
        return digest

    def close(self):
        self.store.close()


def command_documents(database):
    documents = []
    for sql, params in database.executed:
        if "governance.iam_p01_execute" in sql and params.get("command") is not None:
            documents.append(json.loads(params["command"]))
    return documents


class H08_015RootCauseTests(unittest.TestCase):
    def test_006_frozen_and_008_narrow_create_or_replace_remediation(self):
        self.assertEqual(hashlib.sha256(SQL_006.read_bytes()).hexdigest(), FROZEN_006)
        old = SQL_006.read_text("utf-8")
        new = SQL_008.read_text("utf-8")
        self.assertIn(DEFECTIVE_PREFERENCES, old)
        self.assertNotIn(DEFECTIVE_PREFERENCES, new)
        self.assertIn(CORRECTED_PREFERENCES, new)
        self.assertIn("CREATE OR REPLACE FUNCTION governance.iam_p01_execute(", new)
        self.assertNotIn("CREATE FUNCTION governance.iam_p01_execute(", new)
        manifests = (
            ROOT / "deployments/local/acc01/iam-p01-authorization-sources.json",
            ROOT / "deployments/local/acc01/migration-sources.json",
        )
        new_hash = hashlib.sha256(SQL_008.read_bytes()).hexdigest()
        for path in manifests:
            text = path.read_text("utf-8")
            self.assertIn(new_hash, text)
        authorization = json.loads(manifests[0].read_text("utf-8"))
        self.assertEqual(authorization["sha256"], new_hash)

    def test_extracted_function_body_changes_only_the_parentheses(self):
        old = SQL_006.read_text("utf-8")
        new = SQL_008.read_text("utf-8")

        def body(text, header):
            start = text.index(header)
            start = text.index("AS $$", start) + len("AS $$")
            end = text.index("$$;", start)
            return text[start:end]

        old_body = body(old, "CREATE FUNCTION governance.iam_p01_execute(")
        new_body = body(
            new, "CREATE OR REPLACE FUNCTION governance.iam_p01_execute(",
        )
        self.assertEqual(old_body.replace(DEFECTIVE_PREFERENCES, CORRECTED_PREFERENCES), new_body)
        self.assertIn("OWNER TO eaag_s02_owner;", new)
        self.assertIn(
            "GRANT EXECUTE ON FUNCTION governance.iam_p01_execute"
            "(text,jsonb,jsonb,jsonb,text)\n TO eaag_fp005_management,eaag_s02_owner;",
            new,
        )
        self.assertIn(
            "position('(p_command->''preferences'') - ARRAY' in p.prosrc)>0",
            new,
        )
        self.assertIn(
            "position('OR p_command->''preferences'' - ARRAY' in p.prosrc)=0",
            new,
        )

    def test_offline_before_after_precedence_reproduction(self):
        def evaluate(expression, command):
            preferences = command.get("preferences")
            if expression == DEFECTIVE_PREFERENCES:
                # PostgreSQL binds binary '-' tighter than the 'any other'
                # '->' operator. The unknown literal is coerced toward text[],
                # so the expression fails while parsing the array literal.
                raise SyntheticDriverError(
                    "22P02", "invalid input syntax for type text[]: preferences",
                )
            if expression == CORRECTED_PREFERENCES:
                if type(preferences) is not dict:
                    raise SyntheticDriverError("42883", "operator does not exist")
                return bool(set(preferences) - {"locale", "timezone"})
            raise AssertionError("Unexpected expression")

        command = {"preferences": {"locale": "fa", "timezone": "Asia/Tehran"}}
        with self.assertRaises(SyntheticDriverError) as before:
            evaluate(DEFECTIVE_PREFERENCES, command)
        self.assertEqual(before.exception.sqlstate, "22P02")
        self.assertFalse(evaluate(CORRECTED_PREFERENCES, command))
        self.assertTrue(evaluate(
            CORRECTED_PREFERENCES,
            {"preferences": {"locale": "en", "timezone": "UTC", "extra": "x"}},
        ))

    def test_authorization_source_contracts_enforce_the_fix(self):
        candidate, sql = authorization_contracts.validate_source()
        self.assertEqual(
            candidate,
            hashlib.sha256(
                (ROOT / "docs/acc01-iam-p01-source-delta.json").read_bytes()
            ).hexdigest(),
        )
        self.assertIn(CORRECTED_PREFERENCES, sql)
        self.assertNotIn(DEFECTIVE_PREFERENCES, sql)
        with patch(
            "iam_p01_isolated_owner.p01_candidate_identity", return_value="a" * 64,
        ), patch(
            "iam_p01_authorization_successor.verified_authorization_successor",
            return_value=SQL_006.read_text("utf-8"),
        ):
            with self.assertRaises(ValidationRejected) as raised:
                authorization_contracts.validate_source()
        self.assertEqual(str(raised.exception), "008-source-authorization-contract")


class H08_015DiagnosticsTests(unittest.TestCase):
    def test_database_call_attaches_safe_metadata_and_preserves_public_error(self):
        raw = DBAPIError(
            "SELECT secret_table FROM secret_schema",
            {"parameter": "parameter-secret"},
            SyntheticDriverError("22P02", "raw-driver-message-secret"),
            True,
        )
        with self.assertRaises(DependencyUnavailable) as caught:
            database_call(
                lambda: (_ for _ in ()).throw(raw),
                capability="identity.update",
            )
        error = caught.exception
        self.assertEqual(str(error), "Persistence operation failed")
        self.assertIsNone(error.__cause__)
        self.assertTrue(error.__suppress_context__)
        self.assertEqual(safe_sqlstate(error), "22P02")
        self.assertEqual(error.diagnostic, {
            "sqlstate": "22P02",
            "exceptionCategory": "dbapi_error",
            "translationCategory": "dependency_unavailable",
            "contractId": "identity.update",
            "dependencyComponentId": "eaag_persistence.repositories",
            "causeChain": (
                "dbapi_error", "driver_error", "invalid_text_representation",
            ),
        })
        for secret in (
            "raw-driver-message-secret", "parameter-secret", "secret_schema",
            "secret_table", "SELECT",
        ):
            self.assertNotIn(secret, repr(error.diagnostic))
            self.assertNotIn(secret, str(error))

    def test_integrity_and_concurrency_translations_keep_metadata(self):
        cases = (
            (IntegrityError, "23505", ConcurrencyConflict, "Resource conflict",
             "conflict", "unique_violation"),
            (IntegrityError, "23503", MissingReference,
             "Required reference is unavailable", "missing_reference",
             "foreign_key_violation"),
            (IntegrityError, "23514", InvariantViolation,
             "Persistence constraint rejected the change", "invalid_state",
             "check_violation"),
            (DBAPIError, "40001", ConcurrencyConflict,
             "Transaction concurrency conflict; no automatic retry", "conflict",
             "serialization_failure"),
            (DBAPIError, "40P01", ConcurrencyConflict,
             "Transaction concurrency conflict; no automatic retry", "conflict",
             "deadlock"),
            (DBAPIError, "42501", AuthorizationDenied,
             "Database operation denied", "authorization_denied",
             "insufficient_privilege"),
        )
        for cls, state, expected_type, message, translation, cause in cases:
            with self.subTest(sqlstate=state):
                error = cls(
                    "secret SQL", {"secret": "secret-param"},
                    SyntheticDriverError(state, "secret driver message"),
                )
                with self.assertRaises(expected_type) as caught:
                    database_call(lambda error=error: (_ for _ in ()).throw(error))
                translated = caught.exception
                self.assertEqual(str(translated), message)
                self.assertIsNone(translated.__cause__)
                self.assertEqual(safe_sqlstate(translated), state)
                self.assertEqual(translated.diagnostic["sqlstate"], state)
                self.assertEqual(
                    translated.diagnostic["translationCategory"], translation,
                )
                self.assertIn(cause, translated.diagnostic["causeChain"])
                self.assertNotIn("secret", repr(translated.diagnostic))

    def test_wrapped_driver_sqlstate_is_recovered_from_cause_chain(self):
        inner = SyntheticDriverError("22P02", "wrapped raw secret")
        outer = Exception("outer wrapper secret")
        outer.__cause__ = inner
        wrapped = DBAPIError(
            "SQL secret", {"param": "secret-param"}, outer, True,
        )
        with self.assertRaises(DependencyUnavailable) as caught:
            database_call(lambda: (_ for _ in ()).throw(wrapped))
        diagnostic = caught.exception.diagnostic
        self.assertEqual(diagnostic["sqlstate"], "22P02")
        self.assertIn("invalid_text_representation", diagnostic["causeChain"])
        self.assertNotIn("secret", repr(diagnostic))

    def test_non_database_sqlalchemy_failure_has_null_sqlstate(self):
        with self.assertRaises(DependencyUnavailable) as caught:
            database_call(
                lambda: (_ for _ in ()).throw(SQLAlchemyError("raw secret SQL")),
                capability="audit",
            )
        error = caught.exception
        self.assertEqual(error.diagnostic["sqlstate"], None)
        self.assertEqual(error.diagnostic["exceptionCategory"], "sqlalchemy_error")
        self.assertEqual(
            error.diagnostic["translationCategory"], "dependency_unavailable",
        )
        self.assertEqual(error.diagnostic["contractId"], "audit")
        self.assertEqual(error.diagnostic["causeChain"], ("sqlalchemy_error",))
        self.assertNotIn("secret", repr(error.diagnostic))

    def test_diagnostics_extend_h08_014_report_for_translated_failure(self):
        tracker = PostgreSQLValidationDiagnostics(
            run_id="nexus-val-" + "7" * 32, candidate_sha256="8" * 64,
            installed_revision="acc01_008",
        )
        tracker.mark_database_operations()
        tracker.begin(
            "application.identity-update-preferences", phase="application-scenarios",
            operation="identity-mutation", expected="accepted",
        )
        raw = DBAPIError(
            "SELECT secret SQL statement",
            {"secret": "parameter-secret"},
            SyntheticDriverError("22P02", "raw message secret"),
            True,
        )
        with self.assertRaises(DependencyUnavailable) as caught:
            database_call(lambda: (_ for _ in ()).throw(raw))
        report = tracker.failure_report(caught.exception)
        self.assertEqual(report["schemaVersion"], SCHEMA_VERSION)
        self.assertEqual(report["failedCheckId"], "application.identity-update-preferences")
        self.assertEqual(report["failureClassification"], "dependency_unavailable")
        self.assertEqual(report["sqlstate"], "22P02")
        self.assertEqual(report["recoveredSqlstate"], "22P02")
        self.assertEqual(report["observedOutcomeCategory"], "database-rejected")
        self.assertEqual(
            report["dependencyComponentId"], "eaag_persistence.repositories",
        )
        self.assertEqual(report["contractId"], "owned-persistence")
        self.assertEqual(
            report["applicationOperationId"], "application.identity-update-preferences",
        )
        self.assertEqual(report["failureOriginLayer"], "persistence-translation")
        self.assertEqual(report["exceptionCategory"], "dbapi_error")
        self.assertEqual(report["translationCategory"], "dependency_unavailable")
        self.assertEqual(report["causeChain"], [
            "dbapi_error", "driver_error", "invalid_text_representation",
        ])
        self.assertEqual(report["transactionPhase"], "application-scenarios")
        self.assertEqual(report["transactionOutcome"], "unknown")
        self.assertFalse(report["transactionOutcomeConfirmed"])
        self.assertEqual(report["transactionOutcomeCertainty"], "indeterminate")
        self.assertFalse(report["productionAllowed"])
        serialized = PostgreSQLValidationDiagnostics.serialize(report)
        for secret in (
            "SELECT secret SQL statement", "parameter-secret", "raw message secret",
            "secret_table",
        ):
            self.assertNotIn(secret, serialized)

    def test_diagnostics_report_confirmed_rollback_vs_indeterminate(self):
        class Transaction:
            def __init__(self, fail=False):
                self.fail = fail

            def rollback(self):
                if self.fail:
                    raise RuntimeError("rollback-secret")

            def commit(self):
                pass

        class Connection:
            def __init__(self, transaction):
                self.transaction = transaction

            def begin(self):
                return self.transaction

            def close(self):
                pass

        class Engine:
            def __init__(self, fail=False):
                self.transaction = Transaction(fail)
                self.connection = Connection(self.transaction)

            def connect(self):
                return self.connection

        tracker = PostgreSQLValidationDiagnostics(
            run_id="nexus-val-" + "9" * 32, candidate_sha256="a" * 64,
        )
        tracker.mark_database_operations()
        tracker.begin(
            "fixture-init.transaction", phase="fixture-init",
            fixture_phase="workspaces", operation="fixture-insert",
            expected="accepted",
        )
        primary = synthetic_dbapi_error("23505", "secret duplicate")
        with self.assertRaises(DBAPIError):
            with tracker.transaction(Engine(), phase="fixture-init"):
                raise primary
        report = tracker.failure_report(primary)
        self.assertEqual(report["transactionOutcome"], "rolled_back")
        self.assertTrue(report["transactionOutcomeConfirmed"])
        self.assertEqual(report["transactionOutcomeCertainty"], "confirmed")
        self.assertEqual(report["recoveredSqlstate"], "23505")
        self.assertEqual(report["exceptionCategory"], "dbapi_error")
        self.assertEqual(report["failureOriginLayer"], "database-driver")
        self.assertEqual(report["dependencyComponentId"], "database-driver")
        self.assertIsNone(report["translationCategory"])
        self.assertEqual(report["causeChain"], ["dbapi_error", "driver_error"])

        failed = PostgreSQLValidationDiagnostics()
        failed.mark_database_operations()
        failed.begin(
            "fixture-init.transaction", phase="fixture-init",
            fixture_phase="workspaces", operation="fixture-insert",
            expected="accepted",
        )
        with self.assertRaises(DBAPIError):
            with failed.transaction(Engine(fail=True), phase="fixture-init"):
                raise primary
        indeterminate = failed.failure_report(primary)
        self.assertEqual(indeterminate["transactionOutcome"], "rollback_indeterminate")
        self.assertFalse(indeterminate["transactionOutcomeConfirmed"])
        self.assertEqual(indeterminate["transactionOutcomeCertainty"], "indeterminate")

    def test_diagnostics_non_db_null_sqlstate_and_redaction(self):
        tracker = PostgreSQLValidationDiagnostics()
        tracker.mark_database_operations()
        tracker.begin(
            "application.identity-update-preferences", phase="application-scenarios",
            operation="identity-mutation", expected="accepted",
        )
        with self.assertRaises(DependencyUnavailable) as caught:
            database_call(
                lambda: (_ for _ in ()).throw(
                    SQLAlchemyError("raw connection postgresql://user:secret@host/db")
                ),
            )
        report = tracker.failure_report(caught.exception)
        self.assertIsNone(report["sqlstate"])
        self.assertIsNone(report["recoveredSqlstate"])
        self.assertEqual(report["exceptionCategory"], "sqlalchemy_error")
        self.assertEqual(report["causeChain"], ["sqlalchemy_error"])
        self.assertEqual(report["failureOriginLayer"], "persistence-translation")
        self.assertEqual(report["translationCategory"], "dependency_unavailable")
        serialized = PostgreSQLValidationDiagnostics.serialize(report)
        self.assertNotIn("postgresql://", serialized)
        self.assertNotIn("user:secret", serialized)

        error = DependencyUnavailable("raw secret message")
        error.diagnostic = {
            "sqlstate": "22P02",
            "exceptionCategory": "secret-category",
            "translationCategory": "secret-translation",
            "contractId": "secret-contract",
            "dependencyComponentId": "secret-component",
            "causeChain": ["secret-cause", "invalid_text_representation"],
            "rawMessage": "secret-raw-diagnostic",
        }
        redacted = tracker.failure_report(error)
        self.assertEqual(redacted["exceptionCategory"], "domain_error")
        self.assertIsNone(redacted["translationCategory"])
        self.assertIsNone(redacted["contractId"])
        self.assertEqual(redacted["dependencyComponentId"], "application")
        self.assertEqual(redacted["causeChain"], ["invalid_text_representation"])
        self.assertEqual(redacted["recoveredSqlstate"], "22P02")
        serialized = PostgreSQLValidationDiagnostics.serialize(redacted)
        for secret in (
            "secret-category", "secret-translation", "secret-contract",
            "secret-component", "secret-cause", "secret-raw-diagnostic",
            "raw secret message",
        ):
            self.assertNotIn(secret, serialized)

    def test_validation_tracker_output_contract_remains_writeable(self):
        import tempfile

        tracker = PostgreSQLValidationDiagnostics(
            run_id="nexus-val-" + "b" * 32, candidate_sha256="c" * 64,
        )
        tracker.begin(
            "attestation.file-and-profile", phase="attestation",
            operation="target-verification", expected="accepted",
        )
        tracker.complete()
        with tempfile.TemporaryDirectory(prefix="h08-015-diag-") as directory:
            output = Path(directory) / "postgresql-validation.json"
            path = write_diagnostics_file(output, tracker.success_report())
            self.assertIsNotNone(path)
            self.assertIsNone(write_diagnostics_file(output, tracker.success_report()))
            report = json.loads(path.read_text("utf-8"))
            self.assertEqual(report["status"], "passed")
            self.assertEqual(report["completedCheckIds"], ["attestation.file-and-profile"])


class H08_015BehaviorHarnessTests(unittest.TestCase):
    def setUp(self):
        self.harness = Harness()

    def tearDown(self):
        self.harness.close()

    def create_person(self, operation_id="op-create", target="person-a",
                      display_name="Validation Person", password=HARNESS_PASSWORD):
        return self.harness.iam.execute(
            self.harness.token,
            IdentityCommand(
                operation_id, "identity.create", Scope("platform"), target, None,
                ResourceName(display_name),
            ),
            SecretText(password),
        )

    def test_adapter_wiring_and_create_preferences_update_journey(self):
        harness = self.harness
        self.assertEqual(len(harness.verifier.require_endpoint_urls), 1)
        self.assertTrue(harness.store.runtime_ready())
        self.assertGreaterEqual(len(harness.verifier.verify_connections), 1)
        created = self.create_person()
        self.assertEqual(created, {
            "operationId": "op-create", "action": "identity.create",
            "scope": {"type": "platform"}, "principalId": "person-a",
            "version": 1, "outcome": "committed",
        })
        updated = harness.iam.execute(
            harness.token,
            IdentityCommand(
                "op-update-preferences", "identity.update", Scope("platform"),
                "person-a", ConcurrencyVersion(1), ResourceName("Updated Person"),
                None, IdentityPreferences("fa", BusinessTimezone("Asia/Tehran")),
            ),
        )
        self.assertEqual(updated["version"], 2)
        self.assertEqual(updated["outcome"], "committed")
        principal = harness.database.state["principals"]["person-a"]
        self.assertEqual(principal["display_name"], "Updated Person")
        self.assertEqual(principal["locale"], "fa")
        self.assertEqual(principal["business_timezone"], "Asia/Tehran")
        self.assertEqual(principal["version"], 2)
        self.assertEqual(principal["status"], "active")
        statements = harness.database.connections[-1].statements
        self.assertIn("SELECT pg_advisory_xact_lock(310016)", statements)
        self.assertTrue(any("identity.iam_p01_authenticate" in sql for sql in statements))
        self.assertTrue(any("governance.iam_p01_facts" in sql for sql in statements))
        self.assertTrue(any("identity.iam_p01_receipt" in sql for sql in statements))
        self.assertTrue(any("governance.iam_p01_execute" in sql for sql in statements))
        documents = command_documents(harness.database)
        update_command = next(
            document for document in documents
            if document["operationId"] == "op-update-preferences"
        )
        self.assertEqual(update_command, {
            "operationId": "op-update-preferences", "action": "identity.update",
            "scope": {"type": "platform"}, "principalId": "person-a",
            "expectedVersion": 1, "displayName": "Updated Person",
            "preferences": {"locale": "fa", "timezone": "Asia/Tehran"},
        })
        self.assertEqual(harness.database.connections[-1].effective_commits, 1)
        self.assertEqual(harness.database.connections[-1].effective_rollbacks, 0)
        detail = harness.iam.read(harness.token, Scope("platform"), "person-a")
        self.assertEqual(detail["preferences"], {
            "locale": "fa", "timezone": "Asia/Tehran",
        })
        activity = harness.iam.read(
            harness.token, Scope("platform"), "person-a", "identity.activity.read",
        )
        actions = [item["action"] for item in activity["items"]]
        self.assertIn("identity.create", actions)
        self.assertIn("identity.update", actions)

    def test_downstream_lifecycle_session_and_activity_compatibility(self):
        harness = self.harness
        self.create_person()
        harness.iam.execute(
            harness.token,
            IdentityCommand(
                "op-update", "identity.update", Scope("platform"), "person-a",
                ConcurrencyVersion(1), ResourceName("Updated Person"), None,
                IdentityPreferences("fa", BusinessTimezone("Asia/Tehran")),
            ),
        )
        harness.add_session("person-a", "person-session")
        inventory = harness.iam.read(
            harness.token, Scope("platform"), "person-a", "identity.sessions.read",
        )
        self.assertEqual(len(inventory["items"]), 1)
        self.assertTrue(inventory["items"][0]["live"])
        revoked = harness.iam.execute(
            harness.token,
            IdentityCommand(
                "op-revoke", "identity.sessions.revoke", Scope("platform"),
                "person-a", ConcurrencyVersion(1), None, "person-session",
            ),
        )
        self.assertEqual(revoked["version"], 2)
        self.assertEqual(
            harness.iam.read(
                harness.token, Scope("platform"), "person-a",
                "identity.sessions.read",
            )["items"][0]["revoked"],
            True,
        )
        disabled = harness.iam.execute(
            harness.token,
            IdentityCommand(
                "op-suspend", "identity.suspend", Scope("platform"), "person-a",
                ConcurrencyVersion(2),
            ),
        )
        self.assertEqual(disabled["version"], 3)
        principal = harness.database.state["principals"]["person-a"]
        self.assertEqual(principal["status"], "disabled")
        self.assertEqual(principal["business_timezone"], "Asia/Tehran")
        enabled = harness.iam.execute(
            harness.token,
            IdentityCommand(
                "op-reactivate", "identity.reactivate", Scope("platform"),
                "person-a", ConcurrencyVersion(3),
            ),
        )
        self.assertEqual(enabled["version"], 4)
        self.assertEqual(
            harness.database.state["principals"]["person-a"]["business_timezone"],
            "Asia/Tehran",
        )
        self.assertEqual(
            harness.database.state["principals"]["person-a"]["status"], "active",
        )

    def test_authorization_and_cross_tenant_denial_audit_without_mutation(self):
        harness = self.harness
        self.create_person()
        before_memberships = copy.deepcopy(harness.database.state["org_memberships"])
        denied_operations = (
            ("foreign-org", None),
            ("org-a", "ws-foreign"),
            ("foreign-org", "foreign-ws"),
        )
        for index, (org, workspace) in enumerate(denied_operations, 1):
            scope = (
                Scope("organization", OrganizationId(org))
                if workspace is None
                else Scope("workspace", OrganizationId(org), WorkspaceId(workspace))
            )
            with self.subTest(org=org, workspace=workspace):
                with self.assertRaises(AuthorizationDenied):
                    harness.iam.execute(
                        harness.token,
                        IdentityCommand(
                            f"op-workspace-{index}", "membership.add", scope,
                            "person-a", None,
                        ),
                    )
        self.assertEqual(
            harness.database.state["org_memberships"], before_memberships,
        )
        denial_events = [
            event for event in harness.database.state["audit_events"]
            if event["outcome"] == "denied"
        ]
        self.assertTrue(denial_events)
        for event in denial_events:
            self.assertIsNone(event["resourceId"])
            self.assertIsNone(event["resourceKind"])
        command_docs = command_documents(harness.database)
        self.assertFalse(any(
            doc["action"] == "membership.add" for doc in command_docs
        ))

    def test_platform_authorization_denial_and_no_partial_mutation(self):
        harness = self.harness
        self.create_person()
        harness.database.state["platform_permissions"]["p01-actor"].discard(
            "identity.update",
        )
        with self.assertRaises(AuthorizationDenied):
            harness.iam.execute(
                harness.token,
                IdentityCommand(
                    "op-unauthorized", "identity.update", Scope("platform"),
                    "person-a", ConcurrencyVersion(1), ResourceName("No Change"),
                ),
            )
        principal = harness.database.state["principals"]["person-a"]
        self.assertEqual(principal["version"], 1)
        self.assertEqual(principal["display_name"], "Validation Person")
        self.assertNotIn(
            ("p01-actor", "op-unauthorized"), harness.database.state["receipts"],
        )
        denial_events = [
            event for event in harness.database.state["audit_events"]
            if event["outcome"] == "denied"
        ]
        self.assertEqual(len(denial_events), 1)
        self.assertEqual(denial_events[0]["action"], "identity.update")
        self.assertIsNone(denial_events[0]["resourceId"])
        self.assertFalse(any(
            document["operationId"] == "op-unauthorized"
            for document in command_documents(harness.database)
        ))

    def test_invalid_preferences_rejected_at_production_dispatch_boundary(self):
        harness = self.harness
        self.create_person()
        before = copy.deepcopy(harness.database.state)
        base = {
            "operationId": "op-invalid-preferences", "action": "identity.update",
            "scope": {"type": "platform"}, "principalId": "person-a",
            "expectedVersion": 1, "displayName": "Invalid Preferences",
        }
        invalid_values = (
            {"locale": "de", "timezone": "UTC"},
            {"locale": "en", "timezone": "Mars/Olympus"},
            {"locale": "en", "timezone": "UTC", "extra": "x"},
        )
        for preferences in invalid_values:
            with self.subTest(preferences=preferences):
                with self.assertRaises(InvalidValue):
                    iam_runtime.dispatch(
                        harness.iam, harness.token, "POST",
                        "/api/v1/iam/operations", {**base, "preferences": preferences}, {},
                    )
        self.assertEqual(harness.database.state, before)
        self.assertFalse(any(
            document["operationId"] == "op-invalid-preferences"
            for document in command_documents(harness.database)
        ))

    def test_audit_failure_rolls_back_business_receipt_and_audit(self):
        harness = self.harness
        self.create_person()
        before = copy.deepcopy(harness.database.state)
        harness.database.fail_audit = True
        with self.assertRaises(DependencyUnavailable) as caught:
            harness.iam.execute(
                harness.token,
                IdentityCommand(
                    "op-audit-failure", "identity.update", Scope("platform"),
                    "person-a", ConcurrencyVersion(1), ResourceName("Not Committed"),
                    None, IdentityPreferences("fa", BusinessTimezone("Asia/Tehran")),
                ),
            )
        harness.database.fail_audit = False
        error = caught.exception
        self.assertEqual(str(error), "Persistence operation failed")
        self.assertEqual(error.diagnostic["sqlstate"], "53000")
        self.assertEqual(error.diagnostic["translationCategory"], "dependency_unavailable")
        self.assertEqual(harness.database.state, before)
        self.assertNotIn(
            ("p01-actor", "op-audit-failure"), harness.database.state["receipts"],
        )
        self.assertEqual(harness.database.connections[-1].effective_rollbacks, 1)
        self.assertEqual(harness.database.connections[-1].effective_commits, 0)

    def test_dependency_error_maps_to_recovered_sqlstate_and_rollback(self):
        harness = self.harness
        self.create_person()
        before = copy.deepcopy(harness.database.state)
        harness.database.fail_next_execute = lambda: synthetic_dbapi_error(
            "22P02", "invalid input syntax for type text[] raw-secret-message",
        )
        tracker = PostgreSQLValidationDiagnostics(
            run_id="nexus-val-" + "d" * 32, candidate_sha256="e" * 64,
        )
        tracker.mark_database_operations()
        tracker.begin(
            "application.identity-update-preferences", phase="application-scenarios",
            operation="identity-mutation", expected="accepted",
        )
        with self.assertRaises(DependencyUnavailable) as caught:
            harness.iam.execute(
                harness.token,
                IdentityCommand(
                    "op-translated-failure", "identity.update", Scope("platform"),
                    "person-a", ConcurrencyVersion(1), ResourceName("Not Updated"),
                    None, IdentityPreferences("fa", BusinessTimezone("Asia/Tehran")),
                ),
            )
        error = caught.exception
        self.assertEqual(str(error), "Persistence operation failed")
        self.assertIsNone(error.__cause__)
        self.assertEqual(error.diagnostic["sqlstate"], "22P02")
        self.assertEqual(harness.database.state, before)
        report = tracker.failure_report(error)
        self.assertEqual(report["failedCheckId"], "application.identity-update-preferences")
        self.assertEqual(report["sqlstate"], "22P02")
        self.assertEqual(report["recoveredSqlstate"], "22P02")
        self.assertEqual(report["failureClassification"], "dependency_unavailable")
        self.assertEqual(report["failureOriginLayer"], "persistence-translation")
        self.assertEqual(report["contractId"], "owned-persistence")
        self.assertEqual(report["dependencyComponentId"], "eaag_persistence.repositories")
        serialized = PostgreSQLValidationDiagnostics.serialize(report)
        self.assertNotIn("raw-secret-message", serialized)
        self.assertNotIn("synthetic_secret_sql", serialized)
        self.assertEqual(harness.database.connections[-1].effective_rollbacks, 1)
        self.assertEqual(harness.database.connections[-1].effective_commits, 0)

    def test_receipt_idempotency_reconcile_replay_and_conflict(self):
        harness = self.harness
        created = self.create_person()
        with patch.object(
            harness.service.passwords, "hash",
            side_effect=AssertionError("Replay must not hash credential material"),
        ):
            replayed = harness.iam.execute(
                harness.token,
                IdentityCommand(
                    "op-create", "identity.create", Scope("platform"), "person-a",
                    None, ResourceName("Validation Person"),
                ),
                SecretText("different-validation-password-value"),
            )
        self.assertEqual(replayed, created)
        self.assertEqual(
            harness.database.state["principals"]["person-a"]["version"], 1,
        )
        self.assertEqual(
            len(harness.database.state["receipts"]), 1,
        )
        with self.assertRaises(ConcurrencyConflict):
            harness.iam.execute(
                harness.token,
                IdentityCommand(
                    "op-create", "identity.create", Scope("platform"), "person-a",
                    None, ResourceName("Different Person"),
                ),
                SecretText(HARNESS_PASSWORD),
            )
        # Reconstitute the production store over the same durable synthetic state.
        store2 = PostgreSQLIdentityManagementStore(
            harness.service, ReferenceEvaluator(), harness.tokens, harness.clock,
            engine=SyntheticEngine(harness.database), verifier=SyntheticVerifier(),
        )
        service2 = IdentityManagement(store2, harness.service)
        reconciled = service2.reconcile(
            harness.token, Scope("platform"), "op-create", "identity.create",
        )
        self.assertEqual(reconciled, created)
        updated = service2.execute(
            harness.token,
            IdentityCommand(
                "op-update", "identity.update", Scope("platform"), "person-a",
                ConcurrencyVersion(1), ResourceName("Updated Person"), None,
                IdentityPreferences("fa", BusinessTimezone("Asia/Tehran")),
            ),
        )
        self.assertEqual(updated["version"], 2)
        replay_update = service2.execute(
            harness.token,
            IdentityCommand(
                "op-update", "identity.update", Scope("platform"), "person-a",
                ConcurrencyVersion(1), ResourceName("Updated Person"), None,
                IdentityPreferences("fa", BusinessTimezone("Asia/Tehran")),
            ),
        )
        self.assertEqual(replay_update, updated)
        self.assertEqual(
            harness.database.state["principals"]["person-a"]["version"], 2,
        )
        with self.assertRaises(ConcurrencyConflict):
            service2.execute(
                harness.token,
                IdentityCommand(
                    "op-update", "identity.update", Scope("platform"), "person-a",
                    ConcurrencyVersion(1), ResourceName("Different Update"), None,
                    IdentityPreferences("fa", BusinessTimezone("Asia/Tehran")),
                ),
            )
        store2.close()

    def test_commit_failure_translates_and_rolls_back(self):
        harness = self.harness
        before = copy.deepcopy(harness.database.state)
        harness.database.fail_commit = lambda: synthetic_dbapi_error(
            "40001", "serialization raw secret",
        )
        with self.assertRaises(ConcurrencyConflict) as caught:
            self.create_person(operation_id="op-commit-failure")
        self.assertEqual(
            str(caught.exception),
            "Transaction concurrency conflict; no automatic retry",
        )
        self.assertEqual(caught.exception.diagnostic["sqlstate"], "40001")
        self.assertEqual(caught.exception.diagnostic["translationCategory"], "conflict")
        self.assertNotIn("secret", repr(caught.exception.diagnostic))
        self.assertEqual(harness.database.state, before)
        self.assertEqual(harness.database.connections[-1].effective_rollbacks, 1)
        self.assertEqual(harness.database.connections[-1].effective_commits, 0)

    def test_membership_add_and_last_administrator_behavior_compatibility(self):
        harness = self.harness
        self.create_person()
        harness.database.state["admissions"][
            ("p01-actor", "org-a", "person-a")
        ] = True
        added = harness.iam.execute(
            harness.token,
            IdentityCommand(
                "op-org-member", "membership.add",
                Scope("organization", OrganizationId("org-a")), "person-a", None,
            ),
        )
        self.assertEqual(added["version"], 1)
        self.assertEqual(
            harness.database.state["org_memberships"][("org-a", "person-a")]["status"],
            "active",
        )
        suspended = harness.iam.execute(
            harness.token,
            IdentityCommand(
                "op-org-suspend", "membership.suspend",
                Scope("organization", OrganizationId("org-a")), "person-a",
                ConcurrencyVersion(1),
            ),
        )
        self.assertEqual(suspended["version"], 2)
        reactivated = harness.iam.execute(
            harness.token,
            IdentityCommand(
                "op-org-reactivate", "membership.reactivate",
                Scope("organization", OrganizationId("org-a")), "person-a",
                ConcurrencyVersion(2),
            ),
        )
        self.assertEqual(reactivated["version"], 3)
        membership = harness.iam.read(
            harness.token,
            Scope("organization", OrganizationId("org-a")), "person-a",
            "membership.read",
        )
        self.assertEqual(membership["items"][0]["status"], "active")


class H08_015PreservationTests(unittest.TestCase):
    def test_failed_h08_014_run_is_denied_before_docker_or_sql(self):
        self.assertIn(FAILED_H08_014_RUN, permission_successor.PRESERVED_RUNS)
        ownership = plan("a" * 64, "postgres@sha256:" + "b" * 64)
        ownership["runId"] = FAILED_H08_014_RUN
        for module, function in (
            (permission_successor, "apply_isolated_successor"),
            (authorization_successor, "apply_authorization_successor"),
        ):
            with self.subTest(module=module.__name__), \
                    patch("isolated_validation.validate_plan"), \
                    patch("isolated_validation_docker.verify_all") as docker:
                with self.assertRaises(AuthorizationDenied):
                    getattr(module, function)(Mock(), ownership)
                docker.assert_not_called()
        owner_source = (ROOT / "scripts/iam_p01_isolated_owner.py").read_text("utf-8")
        self.assertIn("PRESERVED_RUNS | {H08_FAILED_RUN}", owner_source)
        validator = (
            ROOT / "scripts/iam_p01_postgresql_validation.py"
        ).read_text("utf-8")
        self.assertIn("run.value[\"runId\"] not in PRESERVED_RUNS | {H08_FAILED_RUN}", validator)

    def test_h08_014_archive_is_exact_and_preserved(self):
        self.assertTrue(H08_014_ARCHIVE.is_file())
        self.assertEqual(
            hashlib.sha256(H08_014_ARCHIVE.read_bytes()).hexdigest(),
            H08_014_CANDIDATE,
        )
        archive = json.loads(H08_014_ARCHIVE.read_text("utf-8"))
        self.assertEqual(archive["schemaVersion"], "iam-p01-h08-014-source-v1")
        self.assertEqual(archive["totalTaskPaths"], 163)
        self.assertFalse(archive["productionAllowed"])
        self.assertFalse(archive["runtimeValidationExecuted"])

    def test_h08_013_harness_remains_passing_offline(self):
        if not PWSH:
            self.fail("pwsh is required for offline orchestration tests")
        completed = subprocess.run(
            [PWSH, "-NoProfile", "-File", str(HARNESS)],
            capture_output=True, text=True, encoding="utf-8", timeout=180,
            cwd=str(ROOT),
        )
        self.assertEqual(completed.returncode, 0, completed.stderr + completed.stdout)
        report = json.loads(completed.stdout)
        self.assertEqual(report["schemaVersion"], "iam-p01-h08-013-offline-harness-v1")
        self.assertEqual(report["status"], "passed")
        self.assertTrue(report["syntheticFixturesOnly"])
        self.assertFalse(report["productionAllowed"])


if __name__ == "__main__":
    unittest.main()

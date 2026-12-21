"""Owner-operated standalone HTTP probe for the running ACC-01 demo profile.

Uses only the public loopback HTTP API and an interactive password prompt.
No database credential, service URL override, proxy header or secret argv/env
is accepted. Writes non-secret checkpoint/evidence JSON; never emits passwords,
tokens, cookies, authorization headers, raw response bodies or raw exceptions.
"""

import argparse
import getpass
import http.client
import json
import os
import re
import sys
import urllib.parse
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

HOST, PORT = "127.0.0.1", 8765
ORIGIN = f"http://{HOST}:{PORT}"
IDENTIFIER = re.compile(r"^[a-z][a-z0-9._-]{0,127}$")
TASK = re.compile(r"^acc01-[a-f0-9]{32}$")
COOKIE = "eaag_controlled_session"
SAFE_CODE = re.compile(r"^[A-Z][A-Z0-9_]{0,127}$")
SAFE_TOKEN = re.compile(r"^[a-z][a-z0-9_.-]{0,127}$")
SAFE_ROUTE = re.compile(r"^[A-Za-z0-9_{}/.@:-]{1,256}$")
UUID_VALUE = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$"
)
MODES = frozenset({"journey", "resume", "restart", "recovered", "unavailable"})
ALLOWED_CATEGORIES = frozenset({
    "transport_failure", "authentication_failure", "authorization_denial",
    "contract_mismatch", "unexpected_response", "persistence_failure",
    "validation_assertion", "checkpoint_invalid", "resume_conflict",
    "input_failure", "unexpected_failure",
})
ALLOWED_ACTIONS = frozenset({
    "organization.create", "organization.update", "organization.suspend",
    "organization.reactivate", "workspace.create", "workspace.update",
    "workspace.suspend", "workspace.reactivate",
})
ALLOWED_METHODS = frozenset({"GET", "POST", "PATCH", "LOCAL"})
CHECKPOINT_KEYS = frozenset({
    "profile", "taskId", "organizationId", "organizationName",
    "organizationVersion", "workspaceId", "workspaceName",
    "workspaceVersion", "otherOrganizationId",
})
DEFAULT_WORKSPACE = "Default Workspace"
RENAMED_WORKSPACE = "ACC-01 Workspace Renamed"


class ProbeFailure(Exception):
    """Bounded structured failure; never carries raw exception or response detail."""

    def __init__(self, code, category, *, step=None, operation=None, method=None, route=None,
                 expected_status=None, actual_status=None, request_id=None):
        if not isinstance(code, str) or SAFE_CODE.fullmatch(code) is None:
            code = "ACC01_PROBE_UNEXPECTED_FAILURE"
        if category not in ALLOWED_CATEGORIES:
            category = "unexpected_failure"
        super().__init__(code)
        self.code = code
        self.category = category
        self.step = step
        self.operation = operation
        self.method = method
        self.route = route
        self.expected_status = expected_status if _valid_status(expected_status) else None
        self.actual_status = actual_status if _valid_status(actual_status) else None
        self.request_id = _safe_request_id(request_id)


def _valid_status(value):
    return type(value) is int and 100 <= value <= 599


def _safe_request_id(value):
    return value if isinstance(value, str) and UUID_VALUE.fullmatch(value) else None


def _safe_token(value, default="unknown"):
    return value if isinstance(value, str) and SAFE_TOKEN.fullmatch(value) else default


def _safe_code(value, default="ACC01_PROBE_UNEXPECTED_FAILURE"):
    return value if isinstance(value, str) and SAFE_CODE.fullmatch(value) else default


def _safe_route(value):
    return value if isinstance(value, str) and SAFE_ROUTE.fullmatch(value) else "unknown"


def _safe_method(value):
    return value if isinstance(value, str) and value in ALLOWED_METHODS else "OTHER"


def _request_id_from_headers(headers):
    for key, value in headers:
        if isinstance(key, str) and key.lower() == "x-request-id":
            return _safe_request_id(value.strip() if isinstance(value, str) else None)
    return None


class ProbeTrace:
    """Completed/failed/skipped sanitized step summaries for one probe invocation."""

    def __init__(self, mode):
        self.mode = mode if mode in MODES else "unknown"
        self.current = None
        self.steps = []
        self.started_utc = datetime.now(UTC).isoformat(timespec="seconds")

    def begin(self, step_id, operation, method, route, expected_status=None):
        if self.current is not None:
            raise ProbeFailure("ACC01_PROBE_UNEXPECTED_FAILURE", "unexpected_failure")
        self.current = {
            "step": _safe_token(step_id),
            "operation": _safe_token(operation),
            "method": _safe_method(method),
            "route": _safe_route(route),
            "status": "running",
        }
        if _valid_status(expected_status):
            self.current["expectedStatus"] = expected_status

    def note_response(self, status, headers):
        if self.current is None:
            return
        if _valid_status(status):
            self.current["actualStatus"] = status
        request_id = _request_id_from_headers(headers)
        if request_id is not None:
            self.current["requestId"] = request_id

    def finish(self):
        if self.current is None:
            return
        self.current["status"] = "passed"
        self.steps.append(self.current)
        self.current = None

    def fail(self, failure):
        if self.current is not None:
            if failure.step is None:
                failure.step = self.current["step"]
                failure.operation = self.current["operation"]
                failure.method = self.current["method"]
                failure.route = self.current["route"]
            if failure.expected_status is None:
                failure.expected_status = self.current.get("expectedStatus")
            if failure.actual_status is None:
                failure.actual_status = self.current.get("actualStatus")
            if failure.request_id is None:
                failure.request_id = self.current.get("requestId")
            self.current["status"] = "failed"
            self.current["code"] = _safe_code(failure.code)
            self.current["category"] = (
                failure.category if failure.category in ALLOWED_CATEGORIES
                else "unexpected_failure"
            )
            if failure.expected_status is not None:
                self.current["expectedStatus"] = failure.expected_status
            if failure.actual_status is not None:
                self.current["actualStatus"] = failure.actual_status
            if failure.request_id is not None:
                self.current["requestId"] = failure.request_id
            self.steps.append(self.current)
            self.current = None
            return
        self.steps.append({
            "step": _safe_token(failure.step),
            "operation": _safe_token(failure.operation),
            "method": _safe_method(failure.method),
            "route": _safe_route(failure.route),
            "status": "failed",
            "code": _safe_code(failure.code),
            "category": (
                failure.category if failure.category in ALLOWED_CATEGORIES
                else "unexpected_failure"
            ),
            **(
                {"expectedStatus": failure.expected_status}
                if failure.expected_status is not None else {}
            ),
            **(
                {"actualStatus": failure.actual_status}
                if failure.actual_status is not None else {}
            ),
            **(
                {"requestId": failure.request_id}
                if failure.request_id is not None else {}
            ),
        })

    def skip(self, step_id, operation, method, route, reason="already_persisted"):
        if self.current is not None:
            raise ProbeFailure("ACC01_PROBE_UNEXPECTED_FAILURE", "unexpected_failure")
        self.steps.append({
            "step": _safe_token(step_id),
            "operation": _safe_token(operation),
            "method": _safe_method(method),
            "route": _safe_route(route),
            "status": "skipped",
            "reason": _safe_token(reason),
        })

    @property
    def completed_count(self):
        return sum(1 for item in self.steps if item.get("status") == "passed")

    @property
    def failed_step(self):
        for item in self.steps:
            if item.get("status") == "failed":
                return item.get("step", "unknown")
        return None

    def evidence(self, status):
        public_steps = []
        for item in self.steps:
            entry = {
                "step": _safe_token(item.get("step")),
                "operation": _safe_token(item.get("operation")),
                "method": _safe_method(item.get("method")),
                "route": _safe_route(item.get("route")),
                "status": (
                    item.get("status") if item.get("status") in {
                        "passed", "failed", "skipped",
                    } else "failed"
                ),
            }
            if _valid_status(item.get("expectedStatus")):
                entry["expectedStatus"] = item["expectedStatus"]
            if _valid_status(item.get("actualStatus")):
                entry["actualStatus"] = item["actualStatus"]
            if _safe_request_id(item.get("requestId")) is not None:
                entry["requestId"] = item["requestId"]
            if entry["status"] == "failed":
                entry["code"] = _safe_code(item.get("code"))
                entry["category"] = (
                    item.get("category") if item.get("category") in ALLOWED_CATEGORIES
                    else "unexpected_failure"
                )
            if entry["status"] == "skipped":
                entry["reason"] = _safe_token(item.get("reason"))
            public_steps.append(entry)
        completed = sum(1 for item in public_steps if item["status"] == "passed")
        failed = sum(1 for item in public_steps if item["status"] == "failed")
        skipped = sum(1 for item in public_steps if item["status"] == "skipped")
        failed_step = next(
            (item["step"] for item in public_steps if item["status"] == "failed"), None,
        )
        return {
            "schemaVersion": "acc01-probe-evidence-v1",
            "mode": self.mode,
            "status": "passed" if status == "passed" else "failed",
            "summary": {
                "completed": completed,
                "passed": completed,
                "attempted": completed + failed,
                "failed": failed,
                "skipped": skipped,
                "total": len(public_steps),
                "failedStep": failed_step,
            },
            "steps": public_steps,
        }


_TRACE = ProbeTrace("journey")


def _set_trace(mode):
    global _TRACE
    _TRACE = ProbeTrace(mode)
    return _TRACE


@contextmanager
def probe_step(step_id, operation, method, route, expected_status=None):
    trace = _TRACE
    trace.begin(step_id, operation, method, route, expected_status)
    try:
        yield trace
    except ProbeFailure as failure:
        trace.fail(failure)
        raise
    except (OSError, http.client.HTTPException) as error:
        failure = ProbeFailure(
            "ACC01_PROBE_TRANSPORT_FAILURE", "transport_failure",
        )
        trace.fail(failure)
        raise failure from None
    except (AssertionError, ValueError, KeyError, TypeError):
        failure = ProbeFailure(
            "ACC01_PROBE_VALIDATION_ASSERTION", "validation_assertion",
        )
        trace.fail(failure)
        raise failure from None
    except BaseException as error:
        failure = ProbeFailure(
            "ACC01_PROBE_UNEXPECTED_FAILURE", "unexpected_failure",
        )
        trace.fail(failure)
        raise failure from None
    else:
        trace.finish()


def format_probe_failure(failure, trace=None):
    summary = (
        f"ACC-01 durable probe failed closed; code={_safe_code(failure.code)}; "
        f"category={failure.category if failure.category in ALLOWED_CATEGORIES else 'unexpected_failure'}; "
        f"step={_safe_token(failure.step)}; operation={_safe_token(failure.operation)}; "
        f"method={_safe_method(failure.method)}; route={_safe_route(failure.route)}; "
        f"expectedStatus={failure.expected_status if _valid_status(failure.expected_status) else 'none'}; "
        f"actualStatus={failure.actual_status if _valid_status(failure.actual_status) else 'none'}; "
        f"requestId={failure.request_id or 'none'}"
    )
    if trace is not None:
        summary += f"; completedSteps={trace.completed_count}; failedStep={trace.failed_step or 'none'}"
    return summary


def request(method, path, *, token=None, body=None, headers=None):
    connection = http.client.HTTPConnection(HOST, PORT, timeout=10)
    sent = {"Origin": ORIGIN, "Accept": "application/json"}
    if token is not None:
        sent["Cookie"] = f"{COOKIE}={token}"
    if method != "GET":
        sent["X-EAAG-CSRF"] = "1"
    if body is not None:
        sent["Content-Type"] = "application/json"
        payload = json.dumps(body, separators=(",", ":")).encode("utf-8")
    else:
        payload = None
    if headers:
        sent.update(headers)
    try:
        connection.request(method, path, body=payload, headers=sent)
        response = connection.getresponse()
        raw = response.read()
        response_headers = response.getheaders()
        status = response.status
    except (OSError, http.client.HTTPException, UnicodeError):
        raise ProbeFailure(
            "ACC01_PROBE_TRANSPORT_FAILURE", "transport_failure",
        ) from None
    finally:
        connection.close()
    _TRACE.note_response(status, response_headers)
    parsed = None
    if raw:
        try:
            parsed = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            parsed = None
    return status, response_headers, parsed, raw


def expect(status, expected, action):
    if status == expected:
        return
    if expected >= 400 and 200 <= status < 300:
        code, category = "ACC01_PROBE_EXPECTED_DENIAL_NOT_ENFORCED", "validation_assertion"
    elif status == 401:
        code, category = "ACC01_PROBE_AUTHENTICATION_FAILED", "authentication_failure"
    elif status in {403, 404}:
        code, category = "ACC01_PROBE_AUTHORIZATION_DENIED", "authorization_denial"
    elif status in {500, 503}:
        code, category = "ACC01_PROBE_PERSISTENCE_FAILURE", "persistence_failure"
    else:
        code, category = "ACC01_PROBE_UNEXPECTED_RESPONSE", "unexpected_response"
    raise ProbeFailure(code, category, expected_status=expected, actual_status=status)


def _contract_failure(code="ACC01_PROBE_CONTRACT_MISMATCH"):
    raise ProbeFailure(code, "contract_mismatch")


def _validation_failure(code="ACC01_PROBE_VALIDATION_ASSERTION"):
    raise ProbeFailure(code, "validation_assertion")


def _checkpoint_failure():
    raise ProbeFailure("ACC01_PROBE_CHECKPOINT_INVALID", "checkpoint_invalid")


def _resume_conflict():
    raise ProbeFailure("ACC01_PROBE_RESUME_CONFLICT", "resume_conflict")


def _require_identifier(value):
    return isinstance(value, str) and IDENTIFIER.fullmatch(value) is not None


def _validate_timestamp(value):
    if not isinstance(value, str) or not value or len(value) > 128:
        _contract_failure()
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        _contract_failure()
    if parsed.tzinfo is None:
        _contract_failure()


def validate_resource(value, *, workspace):
    if not isinstance(value, dict):
        _contract_failure()
    required = {
        "organizationId", "name", "status", "version",
        "createdAt", "updatedAt", "settings",
    }
    if workspace:
        required = required | {"workspaceId"}
    optional = {"effectiveStatus", "blockingReason"}
    if workspace:
        optional = optional | {"parentId", "path", "pathRestricted"}
    if not required <= set(value) or set(value) - required - optional:
        _contract_failure()
    if "effectiveStatus" in value and value["effectiveStatus"] not in {"active", "blocked"}:
        _contract_failure()
    if "blockingReason" in value and value["blockingReason"] not in {
        None, "organization_suspended", "workspace_suspended", "workspace_archived",
        "ancestor_suspended", "ancestor_archived", "hierarchy_invalid",
    }:
        _contract_failure()
    if workspace and "parentId" in value and value["parentId"] is not None:
        if not _require_identifier(value["parentId"]):
            _contract_failure()
    if workspace and "pathRestricted" in value and type(value["pathRestricted"]) is not bool:
        _contract_failure()
    if workspace and "path" in value:
        path_items = value["path"]
        if not isinstance(path_items, list) or not 1 <= len(path_items) <= 8:
            _contract_failure()
        for entry in path_items:
            if (
                not isinstance(entry, dict)
                or set(entry) != {"workspaceId", "name"}
                or not _require_identifier(entry.get("workspaceId"))
                or not isinstance(entry.get("name"), str)
                or not 1 <= len(entry["name"]) <= 512
            ):
                _contract_failure()
    if not _require_identifier(value.get("organizationId")):
        _contract_failure()
    if workspace and not _require_identifier(value.get("workspaceId")):
        _contract_failure()
    name = value.get("name")
    if not isinstance(name, str) or not 1 <= len(name) <= 512:
        _contract_failure()
    if value.get("status") not in {"active", "suspended", "archived"}:
        _contract_failure()
    version = value.get("version")
    if type(version) is not int or version < 1:
        _contract_failure()
    _validate_timestamp(value.get("createdAt"))
    _validate_timestamp(value.get("updatedAt"))
    settings = value.get("settings")
    if not isinstance(settings, dict):
        _contract_failure()
    if workspace:
        if set(settings) != {"policyRefs", "businessTimezone"}:
            _contract_failure()
        refs = settings.get("policyRefs")
        if not isinstance(refs, list) or len(refs) > 256:
            _contract_failure()
        for ref in refs:
            if (
                not isinstance(ref, dict)
                or set(ref) != {"resourceId", "revision"}
                or not _require_identifier(ref.get("resourceId"))
                or not _require_identifier(ref.get("revision"))
            ):
                _contract_failure()
        timezone = settings.get("businessTimezone")
        if timezone is not None and (
            not isinstance(timezone, str) or not 1 <= len(timezone) <= 512
        ):
            _contract_failure()
    else:
        if set(settings) != {
            "businessTimezone", "locale", "retentionPolicyRef", "localityPolicyRef",
        }:
            _contract_failure()
        timezone = settings.get("businessTimezone")
        locale = settings.get("locale")
        if (
            not isinstance(timezone, str) or not 1 <= len(timezone) <= 512
            or not isinstance(locale, str) or not 1 <= len(locale) <= 512
        ):
            _contract_failure()
        for key in ("retentionPolicyRef", "localityPolicyRef"):
            item = settings.get(key)
            if item is not None and (
                not isinstance(item, str) or not 1 <= len(item) <= 128
            ):
                _contract_failure()
    return value


def validate_page(body, *, workspace):
    if not isinstance(body, dict) or set(body) != {"items", "total", "offset", "limit"}:
        _contract_failure()
    items = body.get("items")
    total = body.get("total")
    offset = body.get("offset")
    limit = body.get("limit")
    if (
        not isinstance(items, list)
        or type(total) is not int or total < 0
        or type(offset) is not int or offset < 0
        or type(limit) is not int or not 1 <= limit <= 100
    ):
        _contract_failure()
    for item in items:
        validate_resource(item, workspace=workspace)
    return items


def expect_error(body, code):
    if not isinstance(body, dict) or set(body) != {"error"}:
        _contract_failure()
    error = body.get("error")
    if (
        not isinstance(error, dict)
        or set(error) != {"code", "message"}
        or error.get("code") != code
        or not isinstance(error.get("message"), str)
        or not 1 <= len(error["message"]) <= 512
    ):
        _contract_failure()


def validate_contexts(body):
    if not isinstance(body, dict) or set(body) != {"items"}:
        _contract_failure()
    items = body.get("items")
    if not isinstance(items, list):
        _contract_failure()
    for item in items:
        if not isinstance(item, dict):
            _contract_failure()
        kind = item.get("type")
        if kind == "platform":
            if set(item) != {"type"}:
                _contract_failure()
        elif kind == "organization":
            if (
                set(item) != {"type", "organizationId"}
                or not _require_identifier(item.get("organizationId"))
            ):
                _contract_failure()
        elif kind == "workspace":
            if (
                set(item) != {"type", "organizationId", "workspaceId"}
                or not _require_identifier(item.get("organizationId"))
                or not _require_identifier(item.get("workspaceId"))
            ):
                _contract_failure()
        else:
            _contract_failure()
    return items


def read_secret_input(step_id, operation="acquire_password"):
    with probe_step(step_id, operation, "LOCAL", "terminal"):
        try:
            value = getpass.getpass("ACC-01 administrator password (never stored or echoed): ")
        except (EOFError, KeyboardInterrupt, UnicodeError, OSError):
            raise ProbeFailure("ACC01_PROBE_INPUT_FAILURE", "input_failure") from None
        if not isinstance(value, str):
            raise ProbeFailure("ACC01_PROBE_INPUT_FAILURE", "input_failure")
        return value.rstrip("\r\n")


def _extract_session_token(headers):
    candidates = []
    for key, value in headers:
        if (
            isinstance(key, str) and key.lower() == "set-cookie"
            and isinstance(value, str) and value.startswith(COOKIE + "=")
        ):
            parts = [part.strip() for part in value.split(";")]
            candidate = parts[0].split("=", 1)[1]
            if candidate and not any(
                part.lower() == "max-age=0" for part in parts[1:]
            ):
                candidates.append((candidate, parts[1:]))
    if len(candidates) != 1:
        _contract_failure()
    token, attributes = candidates[0]
    if re.fullmatch(r"[A-Za-z0-9_-]{1,1024}", token) is None:
        _contract_failure()
    lowered = {item.lower() for item in attributes}
    if (
        "httponly" not in lowered
        or "samesite=strict" not in lowered
        or "path=/api/v1" not in lowered
    ):
        _contract_failure()
    return token


def login(principal_id, password, *, step_id="auth.login", operation="login"):
    with probe_step(step_id, operation, "POST", "/api/v1/auth/login", 200):
        status, headers, body, _ = request(
            "POST", "/api/v1/auth/login",
            body={"principalId": principal_id, "password": password},
        )
        expect(status, 200, "login")
        if (
            not isinstance(body, dict)
            or set(body) != {
                "principalId", "principalType", "displayName", "status", "version",
            }
            or body.get("principalId") != principal_id
            or body.get("principalType") != "human-user"
            or body.get("status") != "active"
            or not isinstance(body.get("displayName"), str)
            or not 1 <= len(body["displayName"]) <= 512
            or type(body.get("version")) is not int
            or body["version"] < 1
        ):
            _contract_failure()
        return _extract_session_token(headers)


def logout(token, *, step_id="auth.logout", operation="logout"):
    with probe_step(step_id, operation, "POST", "/api/v1/auth/logout", 200):
        status, _, body, _ = request("POST", "/api/v1/auth/logout", token=token)
        expect(status, 200, "logout")
        if not isinstance(body, dict) or set(body) != {"loggedOut"} or body.get("loggedOut") is not True:
            _contract_failure()


def actions(token, organization=None, workspace=None, *,
            step_id="management.actions", operation="read_actions"):
    query = urllib.parse.urlencode({
        key: value for key, value in (
            ("organizationId", organization), ("workspaceId", workspace),
        ) if value is not None
    })
    path = "/api/v1/management/actions" + (("?" + query) if query else "")
    with probe_step(step_id, operation, "GET", "/api/v1/management/actions", 200):
        status, _, body, _ = request("GET", path, token=token)
        expect(status, 200, "actions")
        if (
            not isinstance(body, dict)
            or set(body) != {"actions"}
            or not isinstance(body["actions"], list)
            or any(
                not isinstance(item, str) or item not in ALLOWED_ACTIONS
                for item in body["actions"]
            )
            or len(set(body["actions"])) != len(body["actions"])
        ):
            _contract_failure()
        return set(body["actions"])


def validate_creation_receipt(body):
    if not isinstance(body, dict) or set(body) != {"organization", "defaultWorkspace"}:
        _contract_failure()
    organization, workspace = body["organization"], body["defaultWorkspace"]
    if (
        not isinstance(organization, dict) or set(organization) != {"organizationId", "name"}
        or not isinstance(workspace, dict) or set(workspace) != {"organizationId", "workspaceId"}
        or not isinstance(organization["organizationId"], str)
        or IDENTIFIER.fullmatch(organization["organizationId"]) is None
        or not isinstance(organization["name"], str) or not 1 <= len(organization["name"]) <= 512
        or workspace["organizationId"] != organization["organizationId"]
        or not isinstance(workspace["workspaceId"], str)
        or IDENTIFIER.fullmatch(workspace["workspaceId"]) is None
    ):
        _contract_failure()
    return organization, workspace


def create_organization(token, name, administrator_id, *,
                        step_id="organization.create", operation="create_organization"):
    with probe_step(step_id, operation, "POST", "/api/v1/organizations", 201):
        status, _, body, _ = request(
            "POST", "/api/v1/organizations", token=token,
            body={"name": name, "administratorId": administrator_id},
        )
        expect(status, 201, "create organization")
        org_receipt, ws_receipt = validate_creation_receipt(body)
        if org_receipt["name"] != name:
            _contract_failure()
    # These are separate authorized reads for this self-administrator journey,
    # never response hydration or proof that arbitrary creators can read.
    organization = read_organization(
        token, org_receipt["organizationId"], step_id=step_id + ".read-org",
        operation="read_created_organization",
    )
    default_workspace = read_workspace(
        token, ws_receipt["workspaceId"], step_id=step_id + ".read-workspace",
        operation="read_created_workspace",
    )
    if (organization["version"] != 1 or default_workspace["version"] != 1
        or default_workspace["organizationId"] != organization["organizationId"]
        or default_workspace["name"] != DEFAULT_WORKSPACE):
        _contract_failure()
    return organization, default_workspace


def rename_organization(token, organization_id, name, version, *,
                        step_id="organization.rename", operation="rename_organization"):
    with probe_step(
        step_id, operation, "PATCH", "/api/v1/organizations/{organizationId}", 200,
    ):
        status, _, body, _ = request(
            "PATCH", f"/api/v1/organizations/{organization_id}", token=token,
            body={"name": name, "version": version},
        )
        expect(status, 200, "rename organization")
        value = validate_resource(body, workspace=False)
        if value["organizationId"] != organization_id or value["name"] != name or value["version"] != version + 1:
            _contract_failure()
        return value


def rename_workspace(token, organization_id, workspace_id, name, version, *,
                     step_id="workspace.rename", operation="rename_workspace"):
    with probe_step(step_id, operation, "PATCH", "/api/v1/workspaces/{workspaceId}", 200):
        status, _, body, _ = request(
            "PATCH", f"/api/v1/workspaces/{workspace_id}", token=token,
            body={"name": name, "version": version},
        )
        expect(status, 200, "rename workspace")
        value = validate_resource(body, workspace=True)
        if (
            value["organizationId"] != organization_id
            or value["workspaceId"] != workspace_id
            or value["name"] != name
            or value["version"] != version + 1
        ):
            _contract_failure()
        return value


def lifecycle(token, path, version, transition, *, kind, expected_id,
              step_id, operation):
    route = (
        "/api/v1/workspaces/{workspaceId}/{transition}"
        if kind == "workspace" else
        "/api/v1/organizations/{organizationId}/{transition}"
    )
    with probe_step(step_id, operation, "POST", route, 200):
        status, _, body, _ = request(
            "POST", path + "/" + transition, token=token, body={"version": version},
        )
        expect(status, 200, f"{transition} lifecycle")
        value = validate_resource(body, workspace=kind == "workspace")
        if (
            value["version"] != version + 1
            or value["status"] != ("active" if transition == "reactivate" else "suspended")
            or (
                value["workspaceId"] if kind == "workspace" else value["organizationId"]
            ) != expected_id
        ):
            _contract_failure()
        return value


def discover_organizations(token, search, *, step_id, operation):
    query = urllib.parse.urlencode({"offset": 0, "limit": 25, "search": search})
    with probe_step(step_id, operation, "GET", "/api/v1/organizations", 200):
        status, _, body, _ = request("GET", "/api/v1/organizations?" + query, token=token)
        expect(status, 200, "discover organizations")
        return validate_page(body, workspace=False)


def discover_workspaces(token, organization_id, search, *, step_id, operation):
    query = urllib.parse.urlencode({"offset": 0, "limit": 25, "search": search})
    with probe_step(
        step_id, operation, "GET", "/api/v1/organizations/{organizationId}/workspaces", 200,
    ):
        status, _, body, _ = request(
            "GET", f"/api/v1/organizations/{organization_id}/workspaces?" + query,
            token=token,
        )
        expect(status, 200, "discover workspaces")
        return validate_page(body, workspace=True)


def read_organization(token, organization_id, *, step_id, operation):
    with probe_step(step_id, operation, "GET", "/api/v1/organizations/{organizationId}", 200):
        status, _, body, _ = request("GET", f"/api/v1/organizations/{organization_id}", token=token)
        expect(status, 200, "read organization")
        value = validate_resource(body, workspace=False)
        if value["organizationId"] != organization_id:
            _contract_failure()
        return value


def read_workspace(token, workspace_id, *, step_id, operation):
    with probe_step(step_id, operation, "GET", "/api/v1/workspaces/{workspaceId}", 200):
        status, _, body, _ = request("GET", f"/api/v1/workspaces/{workspace_id}", token=token)
        expect(status, 200, "read workspace")
        value = validate_resource(body, workspace=True)
        if value["workspaceId"] != workspace_id:
            _contract_failure()
        return value


def _load_checkpoint(checkpoint):
    if (
        not isinstance(checkpoint, Path)
        or not checkpoint.is_file() or checkpoint.is_symlink()
        or checkpoint.stat().st_size > 16384
    ):
        _checkpoint_failure()
    try:
        state = json.loads(checkpoint.read_text("utf-8"))
    except (OSError, UnicodeError, ValueError):
        _checkpoint_failure()
    task = os.environ.get("NEXUS_DEMO_TASK_ID", "")
    if TASK.fullmatch(task) is None:
        _checkpoint_failure()
    if (
        not isinstance(state, dict)
        or set(state) != CHECKPOINT_KEYS
        or state.get("profile") != "acc01-demo-v1"
        or state.get("taskId") != task
        or not _require_identifier(state.get("organizationId"))
        or not _require_identifier(state.get("workspaceId"))
        or not _require_identifier(state.get("otherOrganizationId"))
        or state.get("organizationId") == state.get("otherOrganizationId")
        or state.get("organizationName") != f"ACC-01 Org A {task} Renamed"
        or state.get("organizationVersion") != 4
        or state.get("workspaceName") != RENAMED_WORKSPACE
        or state.get("workspaceVersion") != 4
    ):
        _checkpoint_failure()
    return state


def _write_checkpoint(checkpoint, state):
    if (
        not checkpoint.parent.is_dir() or checkpoint.exists() or checkpoint.is_symlink()
    ):
        _checkpoint_failure()
    created = False
    try:
        with checkpoint.open("x", encoding="utf-8") as stream:
            created = True
            json.dump(state, stream, indent=2)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
    except (OSError, UnicodeError):
        if created:
            try:
                if checkpoint.is_file() and not checkpoint.is_symlink():
                    checkpoint.unlink()
            except OSError:
                pass
        raise ProbeFailure(
            "ACC01_PROBE_CHECKPOINT_WRITE_FAILED", "persistence_failure",
        ) from None


def _write_evidence(path, evidence):
    if (
        not isinstance(path, Path)
        or not path.parent.is_dir() or path.exists() or path.is_symlink()
    ):
        raise ProbeFailure("ACC01_PROBE_EVIDENCE_WRITE_FAILED", "persistence_failure")
    created = False
    try:
        with path.open("x", encoding="utf-8") as stream:
            created = True
            json.dump(evidence, stream, indent=2)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
    except (OSError, UnicodeError):
        if created:
            try:
                if path.is_file() and not path.is_symlink():
                    path.unlink()
            except OSError:
                pass
        raise ProbeFailure("ACC01_PROBE_EVIDENCE_WRITE_FAILED", "persistence_failure") from None


def _org_state(org_id, name, version, status):
    return {
        "id": org_id, "name": name, "version": version, "status": status,
    }


def _ws_state(ws_id, org_id, name, version, status):
    return {
        "id": ws_id, "organizationId": org_id, "name": name,
        "version": version, "status": status,
    }


def _allowed_org_a_state(name, version, status, task):
    original = f"ACC-01 Org A {task}"
    renamed = original + " Renamed"
    return (name, version, status) in {
        (original, 1, "active"),
        (renamed, 2, "active"),
        (renamed, 3, "suspended"),
        (renamed, 4, "active"),
    }


def _allowed_ws_a_state(name, version, status):
    return (name, version, status) in {
        (DEFAULT_WORKSPACE, 1, "active"),
        (RENAMED_WORKSPACE, 2, "active"),
        (RENAMED_WORKSPACE, 3, "suspended"),
        (RENAMED_WORKSPACE, 4, "active"),
    }


def _validate_org_a_workspace_matrix(org_state, ws_state, task):
    original = f"ACC-01 Org A {task}"
    renamed = original + " Renamed"
    org_key = (org_state["name"], org_state["version"], org_state["status"])
    ws_key = (ws_state["name"], ws_state["version"], ws_state["status"])
    allowed = (
        {(original, 1, "active")},
        {
            (renamed, 2, "active"), (renamed, 3, "suspended"),
            (renamed, 4, "active"),
        },
    )
    if org_key not in allowed[0] | allowed[1]:
        _resume_conflict()
    if org_key in allowed[0]:
        if ws_key != (DEFAULT_WORKSPACE, 1, "active"):
            _resume_conflict()
    elif org_key == (renamed, 2, "active"):
        if ws_key not in {
            (DEFAULT_WORKSPACE, 1, "active"),
            (RENAMED_WORKSPACE, 2, "active"),
            (RENAMED_WORKSPACE, 3, "suspended"),
            (RENAMED_WORKSPACE, 4, "active"),
        }:
            _resume_conflict()
    else:
        if ws_key != (RENAMED_WORKSPACE, 4, "active"):
            _resume_conflict()


def _reconcile_journey_resources(token, administrator_id, task):
    original_a = f"ACC-01 Org A {task}"
    renamed_a = original_a + " Renamed"
    name_b = f"ACC-01 Org B {task}"

    org_rows = discover_organizations(
        token, original_a, step_id="resume.discover.organizations.a",
        operation="reconcile_organization_a",
    )
    if len(org_rows) > 1:
        _resume_conflict()
    org_a = None
    if org_rows:
        row = org_rows[0]
        if (
            not _allowed_org_a_state(
                row["name"], row["version"], row["status"], task,
            )
        ):
            _resume_conflict()
        org_a = _org_state(
            row["organizationId"], row["name"], row["version"], row["status"],
        )

    other_rows = discover_organizations(
        token, name_b, step_id="resume.discover.organizations.b",
        operation="reconcile_organization_b",
    )
    if len(other_rows) > 1:
        _resume_conflict()
    org_b = None
    if other_rows:
        row = other_rows[0]
        if (
            row["name"] != name_b or row["version"] != 1
            or row["status"] != "active"
        ):
            _resume_conflict()
        org_b = _org_state(
            row["organizationId"], row["name"], row["version"], row["status"],
        )

    if org_a is None and org_b is not None:
        _resume_conflict()
    if org_a is not None and org_a["name"] != original_a:
        if org_b is None:
            _resume_conflict()

    if org_a is None:
        created_a, ws_a = create_organization(
            token, original_a, administrator_id,
            step_id="resume.organization.create.a", operation="resume_create_organization_a",
        )
        org_a = _org_state(
            created_a["organizationId"], created_a["name"],
            created_a["version"], created_a["status"],
        )
        ws_a_state = _ws_state(
            ws_a["workspaceId"], ws_a["organizationId"], ws_a["name"],
            ws_a["version"], ws_a["status"],
        )
    elif org_a["name"] == original_a and org_a["version"] == 1:
        ws_rows = discover_workspaces(
            token, org_a["id"], "", step_id="resume.discover.workspaces.a",
            operation="reconcile_workspace_a",
        )
        if len(ws_rows) != 1:
            _resume_conflict()
        row = ws_rows[0]
        if not _allowed_ws_a_state(row["name"], row["version"], row["status"]):
            _resume_conflict()
        ws_a_state = _ws_state(
            row["workspaceId"], row["organizationId"], row["name"],
            row["version"], row["status"],
        )
    else:
        ws_rows = discover_workspaces(
            token, org_a["id"], "", step_id="resume.discover.workspaces.a",
            operation="reconcile_workspace_a",
        )
        if len(ws_rows) != 1:
            _resume_conflict()
        row = ws_rows[0]
        if not _allowed_ws_a_state(row["name"], row["version"], row["status"]):
            _resume_conflict()
        ws_a_state = _ws_state(
            row["workspaceId"], row["organizationId"], row["name"],
            row["version"], row["status"],
        )

    if org_b is None:
        created_b, ws_b = create_organization(
            token, name_b, administrator_id,
            step_id="resume.organization.create.b", operation="resume_create_organization_b",
        )
        org_b = _org_state(
            created_b["organizationId"], created_b["name"],
            created_b["version"], created_b["status"],
        )
        ws_b_state = _ws_state(
            ws_b["workspaceId"], ws_b["organizationId"], ws_b["name"],
            ws_b["version"], ws_b["status"],
        )
    else:
        ws_b_rows = discover_workspaces(
            token, org_b["id"], "", step_id="resume.discover.workspaces.b",
            operation="reconcile_workspace_b",
        )
        if len(ws_b_rows) != 1:
            _resume_conflict()
        row = ws_b_rows[0]
        if (
            row["name"] != DEFAULT_WORKSPACE or row["version"] != 1
            or row["status"] != "active"
        ):
            _resume_conflict()
        ws_b_state = _ws_state(
            row["workspaceId"], row["organizationId"], row["name"],
            row["version"], row["status"],
        )

    if (
        org_a["id"] == org_b["id"]
        or ws_a_state["id"] == ws_b_state["id"]
        or ws_a_state["organizationId"] != org_a["id"]
        or ws_b_state["organizationId"] != org_b["id"]
    ):
        _resume_conflict()
    _validate_org_a_workspace_matrix(org_a, ws_a_state, task)
    return org_a, ws_a_state, org_b, ws_b_state


def _run_journey(admin, checkpoint, resume, task):
    original_a = f"ACC-01 Org A {task}"
    renamed_a = original_a + " Renamed"
    name_b = f"ACC-01 Org B {task}"

    password = ""
    try:
        if resume:
            password = read_secret_input("auth.password_input.resume")
            token = login(admin, password, step_id="auth.login.resume", operation="resume_login")
            platform_actions = actions(
                token, step_id="management.actions.platform.resume",
                operation="resume_platform_actions",
            )
            if "organization.create" not in platform_actions:
                _validation_failure("ACC01_PROBE_PLATFORM_ACTION_MISSING")
            org_a, ws_a, org_b, ws_b = _reconcile_journey_resources(
                token, admin, task,
            )
        else:
            password = read_secret_input("auth.password_input")
            token = login(admin, password)
            platform_actions = actions(token)
            if "organization.create" not in platform_actions:
                _validation_failure("ACC01_PROBE_PLATFORM_ACTION_MISSING")
            org_a_row, ws_a_row = create_organization(
                token, original_a, admin,
                step_id="organization.create.a", operation="create_organization_a",
            )
            org_b_row, ws_b_row = create_organization(
                token, name_b, admin,
                step_id="organization.create.b", operation="create_organization_b",
            )
            org_a = _org_state(
                org_a_row["organizationId"], org_a_row["name"],
                org_a_row["version"], org_a_row["status"],
            )
            ws_a = _ws_state(
                ws_a_row["workspaceId"], ws_a_row["organizationId"], ws_a_row["name"],
                ws_a_row["version"], ws_a_row["status"],
            )
            org_b = _org_state(
                org_b_row["organizationId"], org_b_row["name"],
                org_b_row["version"], org_b_row["status"],
            )
            ws_b = _ws_state(
                ws_b_row["workspaceId"], ws_b_row["organizationId"], ws_b_row["name"],
                ws_b_row["version"], ws_b_row["status"],
            )
            _validate_org_a_workspace_matrix(org_a, ws_a, task)
            if org_a["id"] == org_b["id"] or ws_a["id"] == ws_b["id"]:
                _contract_failure()

        org_a_id, org_b_id = org_a["id"], org_b["id"]
        ws_a_id = ws_a["id"]

        # Server-side discovery/filtering.
        found_a = discover_organizations(
            token, original_a, step_id="organization.discover.a",
            operation="discover_organization_a",
        )
        if (
            len(found_a) != 1 or found_a[0]["organizationId"] != org_a_id
            or found_a[0]["name"] not in {original_a, renamed_a}
        ):
            _validation_failure("ACC01_PROBE_ORGANIZATION_SEARCH_FAILED")
        found_b = discover_organizations(
            token, name_b, step_id="organization.discover.b",
            operation="discover_organization_b",
        )
        if len(found_b) != 1 or found_b[0]["organizationId"] != org_b_id:
            _validation_failure("ACC01_PROBE_ORGANIZATION_SEARCH_FAILED")

        org_actions = actions(
            token, org_a_id, step_id="management.actions.organization",
            operation="read_organization_actions",
        )
        if org_a["status"] == "active":
            if not {"organization.update", "organization.suspend", "workspace.create"}.issubset(org_actions):
                _validation_failure("ACC01_PROBE_ORGANIZATION_ACTIONS_MISSING")
        elif org_actions != set():
            _validation_failure("ACC01_PROBE_SUSPENDED_ORGANIZATION_ACTIONS_INVALID")
        ws_actions = actions(
            token, org_a_id, ws_a_id, step_id="management.actions.workspace",
            operation="read_workspace_actions",
        )
        if ws_a["status"] == "active":
            if "workspace.update" not in ws_actions:
                _validation_failure("ACC01_PROBE_WORKSPACE_ACTIONS_MISSING")
        elif "workspace.reactivate" not in ws_actions:
            _validation_failure("ACC01_PROBE_WORKSPACE_RECOVERY_ACTION_MISSING")

        # Owner-pair mismatch and unknown selectors reveal nothing.
        for step_id, org_selector, ws_selector in (
            ("isolation.actions.owner_pair", org_b_id, ws_a_id),
            ("isolation.actions.unknown_organization", "foreign", None),
            ("isolation.actions.missing_organization", "missing", None),
        ):
            query = urllib.parse.urlencode({
                key: value for key, value in (
                    ("organizationId", org_selector), ("workspaceId", ws_selector),
                ) if value is not None
            })
            with probe_step(
                step_id, "tenant_owner_pair_isolation", "GET",
                "/api/v1/management/actions", 404,
            ):
                status, _, body, _ = request(
                    "GET", "/api/v1/management/actions?" + query, token=token,
                )
                expect(status, 404, "tenant/owner-pair isolation")
                expect_error(body, "not_found")

        with probe_step(
            "request.duplicate_selector", "duplicate_selector_denial", "GET",
            "/api/v1/management/actions", 400,
        ):
            status, _, body, _ = request(
                "GET",
                f"/api/v1/management/actions?organizationId={org_a_id}"
                f"&organizationId={org_b_id}",
                token=token,
            )
            expect(status, 400, "duplicate selector")
            expect_error(body, "invalid_request")

        with probe_step(
            "request.authority_header_denial", "authority_header_denial", "GET",
            "/api/v1/contexts", 403,
        ):
            status, _, body, _ = request(
                "GET", "/api/v1/contexts", token=token,
                headers={"X-Principal-Id": admin},
            )
            expect(status, 403, "authority header denial")
            expect_error(body, "forbidden")

        # Organization rename and stale-revision preservation.
        if org_a["name"] == original_a:
            renamed = rename_organization(
                token, org_a_id, renamed_a, org_a["version"],
                step_id="organization.rename.a", operation="rename_organization_a",
            )
            org_a = _org_state(
                renamed["organizationId"], renamed["name"],
                renamed["version"], renamed["status"],
            )
        else:
            _TRACE.skip(
                "organization.rename.a", "rename_organization_a", "PATCH",
                "/api/v1/organizations/{organizationId}",
            )
        if org_a["status"] == "active":
            with probe_step(
                "organization.stale_conflict", "stale_revision_conflict", "PATCH",
                "/api/v1/organizations/{organizationId}", 409,
            ):
                status, _, body, _ = request(
                    "PATCH", f"/api/v1/organizations/{org_a_id}", token=token,
                    body={"name": "stale-name", "version": 1},
                )
                expect(status, 409, "stale revision conflict")
                expect_error(body, "revision_conflict")
        else:
            _TRACE.skip(
                "organization.stale_conflict", "stale_revision_conflict", "PATCH",
                "/api/v1/organizations/{organizationId}", "active_state_required",
            )
        current_a = read_organization(
            token, org_a_id, step_id="organization.read.a",
            operation="read_organization_a",
        )
        current_org = _org_state(
            current_a["organizationId"], current_a["name"],
            current_a["version"], current_a["status"],
        )
        if current_org != org_a:
            _validation_failure("ACC01_PROBE_STALE_CONFLICT_MUTATED_ORGANIZATION")

        other_workspaces = discover_workspaces(
            token, org_b_id, "", step_id="workspace.list.b",
            operation="list_other_organization_workspaces",
        )
        if len(other_workspaces) != 1 or other_workspaces[0]["workspaceId"] != ws_b["id"]:
            _validation_failure("ACC01_PROBE_WORKSPACE_ISOLATION_INVALID")

        current_ws = read_workspace(
            token, ws_a_id, step_id="workspace.read.a",
            operation="read_workspace_a",
        )
        current_workspace = _ws_state(
            current_ws["workspaceId"], current_ws["organizationId"], current_ws["name"],
            current_ws["version"], current_ws["status"],
        )
        if current_workspace != ws_a:
            _validation_failure("ACC01_PROBE_WORKSPACE_STATE_MISMATCH")

        if ws_a["name"] == DEFAULT_WORKSPACE:
            renamed_ws = rename_workspace(
                token, org_a_id, ws_a_id, RENAMED_WORKSPACE, ws_a["version"],
                step_id="workspace.rename.a", operation="rename_workspace_a",
            )
            ws_a = _ws_state(
                renamed_ws["workspaceId"], renamed_ws["organizationId"],
                renamed_ws["name"], renamed_ws["version"], renamed_ws["status"],
            )
        else:
            _TRACE.skip(
                "workspace.rename.a", "rename_workspace_a", "PATCH",
                "/api/v1/workspaces/{workspaceId}",
            )

        discovered_ws = discover_workspaces(
            token, org_a_id, RENAMED_WORKSPACE,
            step_id="workspace.discover.a", operation="discover_workspace_a",
        )
        if len(discovered_ws) != 1 or discovered_ws[0]["workspaceId"] != ws_a_id:
            _validation_failure("ACC01_PROBE_WORKSPACE_SEARCH_FAILED")

        if ws_a["name"] == RENAMED_WORKSPACE and ws_a["version"] == 2 and ws_a["status"] == "active":
            suspended_ws = lifecycle(
                token, f"/api/v1/workspaces/{ws_a_id}", ws_a["version"], "suspend",
                kind="workspace", expected_id=ws_a_id,
                step_id="workspace.suspend.a", operation="suspend_workspace_a",
            )
            ws_a = _ws_state(
                suspended_ws["workspaceId"], suspended_ws["organizationId"],
                suspended_ws["name"], suspended_ws["version"], suspended_ws["status"],
            )
        else:
            _TRACE.skip(
                "workspace.suspend.a", "suspend_workspace_a", "POST",
                "/api/v1/workspaces/{workspaceId}/{transition}",
            )
        if ws_a["name"] == RENAMED_WORKSPACE and ws_a["version"] == 3 and ws_a["status"] == "suspended":
            active_ws = lifecycle(
                token, f"/api/v1/workspaces/{ws_a_id}", ws_a["version"], "reactivate",
                kind="workspace", expected_id=ws_a_id,
                step_id="workspace.reactivate.a", operation="reactivate_workspace_a",
            )
            ws_a = _ws_state(
                active_ws["workspaceId"], active_ws["organizationId"],
                active_ws["name"], active_ws["version"], active_ws["status"],
            )
        else:
            _TRACE.skip(
                "workspace.reactivate.a", "reactivate_workspace_a", "POST",
                "/api/v1/workspaces/{workspaceId}/{transition}",
            )
        if ws_a["name"] != RENAMED_WORKSPACE or ws_a["version"] != 4 or ws_a["status"] != "active":
            _validation_failure("ACC01_PROBE_WORKSPACE_FINAL_STATE_INVALID")

        if org_a["name"] == renamed_a and org_a["version"] == 2 and org_a["status"] == "active":
            suspended_org = lifecycle(
                token, f"/api/v1/organizations/{org_a_id}", org_a["version"], "suspend",
                kind="organization", expected_id=org_a_id,
                step_id="organization.suspend.a", operation="suspend_organization_a",
            )
            org_a = _org_state(
                suspended_org["organizationId"], suspended_org["name"],
                suspended_org["version"], suspended_org["status"],
            )
        else:
            _TRACE.skip(
                "organization.suspend.a", "suspend_organization_a", "POST",
                "/api/v1/organizations/{organizationId}/{transition}",
            )

        if org_a["status"] == "suspended":
            with probe_step(
                "contexts.suspended", "contexts_exclude_suspended_organization", "GET",
                "/api/v1/contexts", 200,
            ):
                status, _, contexts, _ = request("GET", "/api/v1/contexts", token=token)
                expect(status, 200, "contexts after suspend")
                items = validate_contexts(contexts)
                if any(
                    isinstance(item, dict) and item.get("organizationId") == org_a_id
                    for item in items
                ):
                    _validation_failure("ACC01_PROBE_SUSPENDED_CONTEXT_VISIBLE")
            active_org = lifecycle(
                token, f"/api/v1/organizations/{org_a_id}", org_a["version"], "reactivate",
                kind="organization", expected_id=org_a_id,
                step_id="organization.reactivate.a", operation="reactivate_organization_a",
            )
            org_a = _org_state(
                active_org["organizationId"], active_org["name"],
                active_org["version"], active_org["status"],
            )
        else:
            _TRACE.skip(
                "contexts.suspended", "contexts_exclude_suspended_organization", "GET",
                "/api/v1/contexts",
            )
            _TRACE.skip(
                "organization.reactivate.a", "reactivate_organization_a", "POST",
                "/api/v1/organizations/{organizationId}/{transition}",
            )

        final_org = read_organization(
            token, org_a_id, step_id="organization.final.read",
            operation="verify_final_organization",
        )
        final_ws = read_workspace(
            token, ws_a_id, step_id="workspace.final.read",
            operation="verify_final_workspace",
        )
        if (
            final_org["name"] != renamed_a or final_org["version"] != 4
            or final_org["status"] != "active"
            or final_ws["name"] != RENAMED_WORKSPACE
            or final_ws["version"] != 4 or final_ws["status"] != "active"
        ):
            _validation_failure("ACC01_PROBE_FINAL_STATE_INVALID")

        logout(token)
        with probe_step(
            "auth.revoked_session", "revoked_session_denial", "GET",
            "/api/v1/contexts", 401,
        ):
            status, _, body, _ = request("GET", "/api/v1/contexts", token=token)
            expect(status, 401, "revoked session denial")
            expect_error(body, "unauthenticated")
        token = login(admin, password, step_id="auth.relogin", operation="relogin")
        relogin_actions = actions(
            token, step_id="management.actions.relogin",
            operation="post_relogin_platform_actions",
        )
        if "organization.create" not in relogin_actions:
            _validation_failure("ACC01_PROBE_POST_RELOGIN_ACTION_MISSING")

        with probe_step(
            "checkpoint.write", "write_checkpoint", "LOCAL", "checkpoint",
        ):
            _write_checkpoint(checkpoint, {
                "profile": "acc01-demo-v1",
                "taskId": task,
                "organizationId": org_a_id,
                "organizationName": renamed_a,
                "organizationVersion": 4,
                "workspaceId": ws_a_id,
                "workspaceName": RENAMED_WORKSPACE,
                "workspaceVersion": 4,
                "otherOrganizationId": org_b_id,
            })
        return "DURABLE_HTTP_JOURNEY_VERIFIED"
    finally:
        password = ""


def journey(administrator_id, checkpoint):
    task = os.environ.get("NEXUS_DEMO_TASK_ID", "")
    with probe_step("environment.check", "validate_environment", "LOCAL", "environment"):
        if TASK.fullmatch(task) is None:
            _validation_failure("ACC01_PROBE_ENVIRONMENT_INVALID")
        if checkpoint.exists() or checkpoint.is_symlink() or not checkpoint.parent.is_dir():
            _checkpoint_failure()
    return _run_journey(administrator_id, checkpoint, False, task)


def resume(administrator_id, checkpoint):
    task = os.environ.get("NEXUS_DEMO_TASK_ID", "")
    with probe_step("environment.check", "validate_environment", "LOCAL", "environment"):
        if TASK.fullmatch(task) is None:
            _validation_failure("ACC01_PROBE_ENVIRONMENT_INVALID")
    if checkpoint.exists() or checkpoint.is_symlink():
        with probe_step("checkpoint.validate", "validate_checkpoint", "LOCAL", "checkpoint"):
            _load_checkpoint(checkpoint)
        return "DURABLE_HTTP_JOURNEY_ALREADY_VERIFIED"
    with probe_step("checkpoint.parent", "validate_checkpoint_parent", "LOCAL", "checkpoint"):
        if not checkpoint.parent.is_dir():
            _checkpoint_failure()
    return _run_journey(administrator_id, checkpoint, True, task)


def verify_checkpoint(administrator_id, checkpoint, mode):
    prefix = "restart" if mode == "restart" else "recovery"
    with probe_step("checkpoint.validate", "validate_checkpoint", "LOCAL", "checkpoint"):
        state = _load_checkpoint(checkpoint)
    with probe_step(
        f"{prefix}.readiness", "readiness", "GET", "/api/v1/health/ready", 200,
    ):
        status, _, _, _ = request("GET", "/api/v1/health/ready")
        expect(status, 200, "readiness after recovery")
    password = ""
    try:
        password = read_secret_input(f"{prefix}.password_input")
        token = login(
            administrator_id, password,
            step_id=f"{prefix}.login", operation=f"{mode}_login",
        )
        with probe_step(
            f"{prefix}.organization.read", "persisted_organization", "GET",
            "/api/v1/organizations/{organizationId}", 200,
        ):
            status, _, org, _ = request(
                "GET", f"/api/v1/organizations/{state['organizationId']}", token=token,
            )
            expect(status, 200, "persisted organization")
            value = validate_resource(org, workspace=False)
            if (
                value["organizationId"] != state["organizationId"]
                or value["name"] != state["organizationName"]
                or value["version"] != state["organizationVersion"]
                or value["status"] != "active"
            ):
                _validation_failure("ACC01_PROBE_PERSISTED_ORGANIZATION_MISMATCH")
        with probe_step(
            f"{prefix}.workspace.read", "persisted_workspace", "GET",
            "/api/v1/workspaces/{workspaceId}", 200,
        ):
            status, _, ws, _ = request(
                "GET", f"/api/v1/workspaces/{state['workspaceId']}", token=token,
            )
            expect(status, 200, "persisted workspace")
            value = validate_resource(ws, workspace=True)
            if (
                value["workspaceId"] != state["workspaceId"]
                or value["organizationId"] != state["organizationId"]
                or value["name"] != state["workspaceName"]
                or value["version"] != state["workspaceVersion"]
                or value["status"] != "active"
            ):
                _validation_failure("ACC01_PROBE_PERSISTED_WORKSPACE_MISMATCH")
        query = urllib.parse.urlencode({
            "offset": 0, "limit": 25, "search": state["workspaceName"],
        })
        with probe_step(
            f"{prefix}.workspace.discover", "persisted_workspace_discovery", "GET",
            "/api/v1/organizations/{organizationId}/workspaces", 200,
        ):
            status, _, page, _ = request(
                "GET",
                f"/api/v1/organizations/{state['organizationId']}/workspaces?" + query,
                token=token,
            )
            expect(status, 200, "persisted workspace discovery")
            items = validate_page(page, workspace=True)
            if (
                page.get("total") != 1 or len(items) != 1
                or items[0]["workspaceId"] != state["workspaceId"]
            ):
                _validation_failure("ACC01_PROBE_PERSISTED_WORKSPACE_DISCOVERY_MISMATCH")
        with probe_step(
            f"{prefix}.isolation.owner_pair", "owner_pair_isolation_after_recovery",
            "GET", "/api/v1/management/actions", 404,
        ):
            status, _, body, _ = request(
                "GET",
                f"/api/v1/management/actions?organizationId={state['otherOrganizationId']}"
                f"&workspaceId={state['workspaceId']}",
                token=token,
            )
            expect(status, 404, "owner-pair isolation after restart")
            expect_error(body, "not_found")
        logout(token, step_id=f"{prefix}.logout", operation=f"{mode}_logout")
        return (
            "DURABLE_RESTART_STATE_VERIFIED"
            if mode == "restart" else "DURABLE_RECOVERY_STATE_VERIFIED"
        )
    finally:
        password = ""


def unavailable():
    with probe_step(
        "outage.readiness", "unavailable_readiness", "GET",
        "/api/v1/health/ready", 503,
    ):
        status, _, _, _ = request("GET", "/api/v1/health/ready")
        expect(status, 503, "unavailable readiness")
    with probe_step(
        "outage.login", "unavailable_login_fail_closed", "POST",
        "/api/v1/auth/login", 503,
    ):
        status, _, body, _ = request(
            "POST", "/api/v1/auth/login",
            body={"principalId": "readiness-probe", "password": "not-a-real-password"},
        )
        expect(status, 503, "unavailable login fail-closed")
        expect_error(body, "identity_unavailable")
    with probe_step(
        "outage.protected_contexts", "unavailable_protected_api_requires_auth", "GET",
        "/api/v1/contexts", 401,
    ):
        status, _, body, _ = request("GET", "/api/v1/contexts")
        expect(status, 401, "unavailable protected API requires auth")
        expect_error(body, "unauthenticated")
    return "DURABLE_OUTAGE_FAIL_CLOSED_VERIFIED"


def _parser():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "mode", choices=["journey", "resume", "restart", "recovered", "unavailable"],
    )
    parser.add_argument("--administrator-id")
    parser.add_argument("--checkpoint")
    parser.add_argument("--evidence")
    return parser


def main(argv=None):
    args = _parser().parse_args(argv)
    trace = _set_trace(args.mode)
    failure = None
    success_token = None
    try:
        if args.mode == "unavailable":
            success_token = unavailable()
        else:
            with probe_step(
                "arguments.validate", "validate_arguments", "LOCAL", "arguments",
            ):
                if (
                    not isinstance(args.administrator_id, str)
                    or IDENTIFIER.fullmatch(args.administrator_id) is None
                ):
                    _validation_failure("ACC01_PROBE_ADMINISTRATOR_REQUIRED")
                if not isinstance(args.checkpoint, str):
                    _validation_failure("ACC01_PROBE_CHECKPOINT_PATH_REQUIRED")
            checkpoint = Path(args.checkpoint)
            if args.mode == "journey":
                success_token = journey(args.administrator_id, checkpoint)
            elif args.mode == "resume":
                success_token = resume(args.administrator_id, checkpoint)
            else:
                success_token = verify_checkpoint(
                    args.administrator_id, checkpoint, args.mode,
                )
    except ProbeFailure as error:
        failure = error
        if (
            trace.current is not None
            or not any(item.get("status") == "failed" for item in trace.steps)
        ):
            trace.fail(failure)
    except BaseException:
        failure = ProbeFailure("ACC01_PROBE_UNEXPECTED_FAILURE", "unexpected_failure")
        trace.fail(failure)
    status = "failed" if failure is not None else "passed"
    if args.evidence:
        try:
            # Evidence delivery is not a journey step: counting it after taking
            # the evidence snapshot made console and JSON counts disagree.
            _write_evidence(Path(args.evidence), trace.evidence(status))
        except ProbeFailure as error:
            if failure is None:
                failure = error
                status = "failed"
    if failure is not None:
        print(format_probe_failure(failure, trace), file=sys.stderr)
        print(
            f"ACC-01 durable probe summary: mode={trace.mode}; status=failed; "
            f"completedSteps={trace.completed_count}; failedStep={trace.failed_step or 'none'}",
            file=sys.stderr,
        )
        return 1
    print(success_token)
    print(
        f"ACC-01 durable probe summary: mode={trace.mode}; status=passed; "
        f"completedSteps={trace.completed_count}; failedStep=none"
    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except SystemExit:
        raise

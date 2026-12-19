"""ACC-01 durable probe and continuation validation regression source.

No network, Docker, database or runtime process is used; HTTP contracts are
exercised through patched transports and temporary non-secret evidence files.
"""

import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import acc01_durable_probe as probe


ROOT = Path(__file__).resolve().parents[2]
TASK_ID = "acc01-" + "a" * 32
UUID_A = "12345678-1234-1234-1234-123456789abc"
ORG_A = "id-org-a"
ORG_B = "id-org-b"
WS_A = "id-ws-a"
WS_B = "id-ws-b"
ORG_A_NAME = f"ACC-01 Org A {TASK_ID}"
ORG_A_RENAMED = ORG_A_NAME + " Renamed"
ORG_B_NAME = f"ACC-01 Org B {TASK_ID}"


def _response_call(status, response_headers=None, response_body=None, raw=b"{}"):
    response_headers = [] if response_headers is None else response_headers

    def call(method, path, *, token=None, body=None, headers=None):
        probe._TRACE.note_response(status, response_headers or [])
        return status, response_headers, response_body, raw

    return call


def _response_sequence(*responses):
    items = list(responses)
    index = 0

    def call(method, path, *, token=None, body=None, headers=None):
        nonlocal index
        if index >= len(items):
            raise AssertionError("Unexpected additional request in test")
        status, headers, body, raw = items[index]
        index += 1
        probe._TRACE.note_response(status, headers or [])
        return status, headers, body, raw

    return call


def _login_headers():
    return [
        (
            "Set-Cookie",
            "eaag_controlled_session=synthetic-token_123; HttpOnly; "
            "SameSite=Strict; Path=/api/v1; Max-Age=3600",
        ),
        (
            "Set-Cookie",
            "eaag_controlled_session=; HttpOnly; SameSite=Strict; "
            "Path=/api/v1/auth; Max-Age=0",
        ),
        ("X-Request-ID", UUID_A),
    ]


def _org_resource(org_id, name, version, status="active", workspace=False):
    result = {
        "organizationId": org_id,
        "name": name,
        "status": status,
        "version": version,
        "createdAt": "2026-12-19T00:00:00+00:00",
        "updatedAt": "2026-12-19T00:00:00+00:00",
        "settings": {
            "businessTimezone": "UTC",
            "locale": "en",
            "retentionPolicyRef": None,
            "localityPolicyRef": None,
        },
    }
    if workspace:
        result["workspaceId"] = WS_A
        result["settings"] = {"businessTimezone": None, "policyRefs": []}
    return result


def _org_row(org_id, name, version, status="active"):
    return {
        "organizationId": org_id,
        "name": name,
        "version": version,
        "status": status,
    }


def _ws_row(ws_id, org_id, name, version, status="active"):
    return {
        "workspaceId": ws_id,
        "organizationId": org_id,
        "name": name,
        "version": version,
        "status": status,
    }


def _valid_checkpoint():
    return {
        "profile": "acc01-demo-v1",
        "taskId": TASK_ID,
        "organizationId": ORG_A,
        "organizationName": ORG_A_RENAMED,
        "organizationVersion": 4,
        "workspaceId": WS_A,
        "workspaceName": probe.RENAMED_WORKSPACE,
        "workspaceVersion": 4,
        "otherOrganizationId": ORG_B,
    }


class DurableProbeContracts(unittest.TestCase):
    def setUp(self):
        self.trace = probe._set_trace("journey")

    def test_interactive_password_input_normalizes_crlf_without_trimming_spaces(self):
        with patch.object(
            probe.getpass, "getpass", return_value="synthetic-password-123 \r\n",
        ):
            self.assertEqual(
                probe.read_secret_input("test.password_input"),
                "synthetic-password-123 ",
            )
        self.assertEqual(self.trace.steps[-1]["status"], "passed")
        self.assertEqual(self.trace.steps[-1]["method"], "LOCAL")
        self.assertEqual(self.trace.steps[-1]["route"], "terminal")

        probe._set_trace("journey")
        with patch.object(probe.getpass, "getpass", side_effect=EOFError("private detail")):
            with self.assertRaises(probe.ProbeFailure) as caught:
                probe.read_secret_input("test.input_closed")
        self.assertEqual(caught.exception.code, "ACC01_PROBE_INPUT_FAILURE")
        self.assertEqual(caught.exception.category, "input_failure")
        rendered = probe.format_probe_failure(caught.exception, probe._TRACE)
        self.assertNotIn("private detail", rendered)
        self.assertEqual(probe._TRACE.failed_step, "test.input_closed")

    def test_login_accepts_actual_principal_and_dual_cookie_contract(self):
        body = {
            "principalId": "admin",
            "principalType": "human-user",
            "displayName": "Synthetic Admin",
            "status": "active",
            "version": 1,
        }
        with patch.object(
            probe, "request",
            side_effect=_response_call(200, _login_headers(), body, b"{}"),
        ):
            token = probe.login("admin", "synthetic-password-123")
        self.assertEqual(token, "synthetic-token_123")
        step = self.trace.steps[-1]
        self.assertEqual(step["step"], "auth.login")
        self.assertEqual(step["expectedStatus"], 200)
        self.assertEqual(step["actualStatus"], 200)
        self.assertEqual(step["requestId"], UUID_A)
        self.assertEqual(step["status"], "passed")

        probe._set_trace("journey")
        bad_body = dict(body)
        bad_body.pop("displayName")
        with patch.object(
            probe, "request",
            side_effect=_response_call(200, _login_headers(), bad_body, b"{}"),
        ):
            with self.assertRaises(probe.ProbeFailure) as caught:
                probe.login("admin", "synthetic-password-123")
        self.assertEqual(caught.exception.code, "ACC01_PROBE_CONTRACT_MISMATCH")
        self.assertEqual(caught.exception.category, "contract_mismatch")
        self.assertEqual(probe._TRACE.failed_step, "auth.login")

    def test_login_authentication_failure_is_classified_without_raw_detail(self):
        with patch.object(
            probe, "request",
            side_effect=_response_call(
                401, [], {"error": {"code": "authentication_failed", "message": "Authentication required."}}, b"{}",
            ),
        ):
            with self.assertRaises(probe.ProbeFailure) as caught:
                probe.login("admin", "wrong-secret-value")
        self.assertEqual(caught.exception.code, "ACC01_PROBE_AUTHENTICATION_FAILED")
        self.assertEqual(caught.exception.category, "authentication_failure")
        self.assertEqual(caught.exception.expected_status, 200)
        self.assertEqual(caught.exception.actual_status, 401)
        rendered = probe.format_probe_failure(caught.exception, probe._TRACE)
        self.assertIn("expectedStatus=200", rendered)
        self.assertIn("actualStatus=401", rendered)
        self.assertNotIn("wrong-secret-value", rendered)

    def test_http_failure_classification_and_transport_failure(self):
        cases = (
            (401, 200, "ACC01_PROBE_AUTHENTICATION_FAILED", "authentication_failure"),
            (403, 200, "ACC01_PROBE_AUTHORIZATION_DENIED", "authorization_denial"),
            (404, 200, "ACC01_PROBE_AUTHORIZATION_DENIED", "authorization_denial"),
            (503, 200, "ACC01_PROBE_PERSISTENCE_FAILURE", "persistence_failure"),
            (200, 409, "ACC01_PROBE_EXPECTED_DENIAL_NOT_ENFORCED", "validation_assertion"),
            (418, 200, "ACC01_PROBE_UNEXPECTED_RESPONSE", "unexpected_response"),
        )
        for status, expected, code, category in cases:
            with self.subTest(status=status, expected=expected):
                with self.assertRaises(probe.ProbeFailure) as caught:
                    probe.expect(status, expected, "classification")
                self.assertEqual(caught.exception.code, code)
                self.assertEqual(caught.exception.category, category)
                self.assertEqual(caught.exception.expected_status, expected)
                self.assertEqual(caught.exception.actual_status, status)

        class _BrokenConnection:
            def __init__(self, *args, **kwargs):
                pass

            def request(self, *args, **kwargs):
                raise OSError("postgresql://secret-connection-detail")

            def close(self):
                pass

        probe._set_trace("journey")
        with patch.object(probe.http.client, "HTTPConnection", return_value=_BrokenConnection()):
            with self.assertRaises(probe.ProbeFailure) as caught:
                with probe.probe_step(
                    "transport.test", "readiness", "GET", "/api/v1/health/ready", 200,
                ):
                    probe.request("GET", "/api/v1/health/ready")
        self.assertEqual(caught.exception.code, "ACC01_PROBE_TRANSPORT_FAILURE")
        self.assertEqual(caught.exception.category, "transport_failure")
        self.assertEqual(probe._TRACE.failed_step, "transport.test")
        rendered = probe.format_probe_failure(caught.exception, probe._TRACE)
        self.assertNotIn("secret-connection-detail", rendered)

    def test_expected_denials_and_error_contracts(self):
        body = {"error": {"code": "revision_conflict", "message": "Resource changed."}}
        with patch.object(
            probe, "request",
            side_effect=_response_call(409, [], body, b"{}"),
        ):
            with probe.probe_step(
                "test.stale_conflict", "stale_revision_conflict", "PATCH",
                "/api/v1/organizations/{organizationId}", 409,
            ):
                status, _, parsed, _ = probe.request(
                    "PATCH", "/api/v1/organizations/id-org-a",
                    body={"name": "stale-name", "version": 1},
                )
                probe.expect(status, 409, "stale revision conflict")
                probe.expect_error(parsed, "revision_conflict")
        self.assertEqual(self.trace.steps[-1]["status"], "passed")

        probe._set_trace("journey")
        with patch.object(
            probe, "request",
            side_effect=_response_call(
                200, [], {"actions": ["unexpected-action"]}, b"{}",
            ),
        ):
            with self.assertRaises(probe.ProbeFailure) as caught:
                probe.actions("synthetic-token")
        self.assertEqual(caught.exception.code, "ACC01_PROBE_CONTRACT_MISMATCH")
        self.assertEqual(caught.exception.category, "contract_mismatch")
        self.assertEqual(probe._TRACE.failed_step, "management.actions")
        with self.assertRaises(probe.ProbeFailure) as caught:
            probe.expect_error({"error": {"code": "wrong", "message": "x"}}, "not_found")
        self.assertEqual(caught.exception.category, "contract_mismatch")

    def test_diagnostic_non_disclosure_and_evidence_generation(self):
        failure = probe.ProbeFailure(
            "secret code", "secret category", step="secret step", operation="secret op",
            method="SECRET", route="secret route", expected_status="secret",
            actual_status=999, request_id="secret cookie",
        )
        rendered = probe.format_probe_failure(failure, probe._TRACE)
        for secret in ("secret code", "secret category", "secret step", "secret op", "secret route", "secret cookie"):
            self.assertNotIn(secret, rendered)
        self.assertIn("code=ACC01_PROBE_UNEXPECTED_FAILURE", rendered)
        self.assertIn("category=unexpected_failure", rendered)

        responses = [
            (503, [], None, b""),
            (
                503, [],
                {"error": {"code": "identity_unavailable", "message": "Identity unavailable."}},
                b"{}",
            ),
            (
                401, [],
                {"error": {"code": "unauthenticated", "message": "Authentication required."}},
                b"{}",
            ),
        ]
        with tempfile.TemporaryDirectory() as temporary:
            evidence_path = Path(temporary) / "outage.evidence.json"
            stdout = io.StringIO()
            with patch.object(probe, "request", side_effect=_response_sequence(*responses)), \
                    contextlib.redirect_stdout(stdout):
                self.assertEqual(
                    probe.main(["unavailable", "--evidence", str(evidence_path)]),
                    0,
                )
            text = evidence_path.read_text("utf-8")
            evidence = json.loads(text)
            self.assertEqual(evidence["mode"], "unavailable")
            self.assertEqual(evidence["status"], "passed")
            self.assertEqual(evidence["summary"]["completed"], 3)
            self.assertEqual(evidence["summary"]["passed"], 3)
            self.assertEqual(evidence["summary"]["attempted"], 3)
            self.assertIn("completedSteps=3;", stdout.getvalue())
            self.assertIn("DURABLE_OUTAGE_FAIL_CLOSED_VERIFIED", stdout.getvalue())
            self.assertNotIn("not-a-real-password", text)
            self.assertNotIn("synthetic-token", stdout.getvalue())

            failure_path = Path(temporary) / "failure.evidence.json"
            stderr = io.StringIO()
            detail = probe.ProbeFailure(
                "ACC01_PROBE_PERSISTENCE_FAILURE", "persistence_failure",
                step="outage.readiness", operation="unavailable_readiness",
                method="GET", route="/api/v1/health/ready",
                expected_status=503, actual_status=500, request_id=UUID_A,
            )
            with patch.object(probe, "unavailable", side_effect=detail), \
                    contextlib.redirect_stderr(stderr):
                self.assertEqual(
                    probe.main(["unavailable", "--evidence", str(failure_path)]),
                    1,
                )
            failure_evidence = json.loads(failure_path.read_text("utf-8"))
            self.assertEqual(failure_evidence["status"], "failed")
            self.assertEqual(failure_evidence["summary"]["failed"], 1)
            self.assertEqual(
                failure_evidence["summary"]["attempted"],
                failure_evidence["summary"]["passed"] + failure_evidence["summary"]["failed"],
            )
            self.assertIn(
                f"completedSteps={failure_evidence['summary']['completed']};",
                stderr.getvalue(),
            )
            self.assertEqual(failure_evidence["summary"]["failedStep"], "outage.readiness")
            self.assertIn("ACC01_PROBE_PERSISTENCE_FAILURE", stderr.getvalue())
            self.assertIn("expectedStatus=503", stderr.getvalue())
            self.assertIn("actualStatus=500", stderr.getvalue())
            self.assertIn(f"requestId={UUID_A}", stderr.getvalue())


class DurableProbeCheckpointAndContinuation(unittest.TestCase):
    def setUp(self):
        self.trace = probe._set_trace("journey")

    def test_checkpoint_validation_write_exclusivity_and_resume_guards(self):
        with patch.dict(os.environ, {"NEXUS_DEMO_TASK_ID": TASK_ID}):
            with tempfile.TemporaryDirectory() as temporary:
                base = Path(temporary)
                checkpoint = base / "durable-journey.json"
                state = _valid_checkpoint()
                probe._write_checkpoint(checkpoint, state)
                self.assertEqual(json.loads(checkpoint.read_text("utf-8")), state)
                with self.assertRaises(probe.ProbeFailure) as caught:
                    probe._write_checkpoint(checkpoint, state)
                self.assertEqual(caught.exception.code, "ACC01_PROBE_CHECKPOINT_INVALID")

                bad = dict(state)
                bad["organizationVersion"] = 3
                bad_path = base / "bad.json"
                bad_path.write_text(json.dumps(bad), encoding="utf-8")
                with self.assertRaises(probe.ProbeFailure) as caught:
                    probe._load_checkpoint(bad_path)
                self.assertEqual(caught.exception.category, "checkpoint_invalid")

                stdout = io.StringIO()
                with patch.object(probe, "_run_journey", side_effect=AssertionError("must not run")), \
                        contextlib.redirect_stdout(stdout):
                    self.assertEqual(
                        probe.main([
                            "resume", "--administrator-id", "admin",
                            "--checkpoint", str(checkpoint),
                        ]),
                        0,
                    )
                self.assertIn("DURABLE_HTTP_JOURNEY_ALREADY_VERIFIED", stdout.getvalue())
                self.assertIn(
                    "checkpoint.validate",
                    [step["step"] for step in probe._TRACE.steps],
                )

                probe._set_trace("journey")
                with patch.object(probe, "_run_journey", side_effect=AssertionError("must not run")):
                    with contextlib.redirect_stderr(io.StringIO()):
                        self.assertEqual(
                            probe.main([
                                "journey", "--administrator-id", "admin",
                                "--checkpoint", str(checkpoint),
                            ]),
                            1,
                        )
                self.assertEqual(probe._TRACE.failed_step, "environment.check")

                fresh = base / "fresh.json"
                with patch.object(
                    probe, "_run_journey", return_value="DURABLE_HTTP_JOURNEY_VERIFIED",
                ) as run:
                    with contextlib.redirect_stdout(io.StringIO()):
                        self.assertEqual(
                            probe.main([
                                "resume", "--administrator-id", "admin",
                                "--checkpoint", str(fresh),
                            ]),
                            0,
                        )
                run.assert_called_once_with("admin", fresh, True, TASK_ID)

    def test_partial_journey_reconciliation_and_conflict_rejection(self):
        default_a = _ws_row(WS_A, ORG_A, probe.DEFAULT_WORKSPACE, 1, "active")
        renamed_a = _ws_row(WS_A, ORG_A, probe.RENAMED_WORKSPACE, 4, "active")
        default_b = _ws_row(WS_B, ORG_B, probe.DEFAULT_WORKSPACE, 1, "active")
        org_a_original = _org_row(ORG_A, ORG_A_NAME, 1, "active")
        org_a_renamed = _org_row(ORG_A, ORG_A_RENAMED, 4, "active")
        org_b = _org_row(ORG_B, ORG_B_NAME, 1, "active")

        with patch.object(
            probe, "discover_organizations", side_effect=[[org_a_renamed], [org_b]],
        ), patch.object(
            probe, "discover_workspaces", side_effect=[[renamed_a], [default_b]],
        ), patch.object(
            probe, "create_organization", side_effect=AssertionError("no duplicate create"),
        ):
            org, ws, other, _ = probe._reconcile_journey_resources(
                "synthetic-token", "admin", TASK_ID,
            )
        self.assertEqual(org["id"], ORG_A)
        self.assertEqual(org["version"], 4)
        self.assertEqual(ws["version"], 4)
        self.assertEqual(other["id"], ORG_B)

        with patch.object(
            probe, "discover_organizations", side_effect=[[org_a_original], []],
        ), patch.object(
            probe, "discover_workspaces", side_effect=[[default_a]],
        ), patch.object(
            probe, "create_organization", return_value=(
                _org_resource(ORG_B, ORG_B_NAME, 1),
                {**_org_resource(ORG_B, probe.DEFAULT_WORKSPACE, 1, workspace=True), "workspaceId": WS_B},
            ),
        ) as create:
            org, ws, other, ws_b = probe._reconcile_journey_resources(
                "synthetic-token", "admin", TASK_ID,
            )
        create.assert_called_once()
        self.assertEqual(org["name"], ORG_A_NAME)
        self.assertEqual(ws["id"], WS_A)
        self.assertEqual(other["id"], ORG_B)
        self.assertEqual(ws_b["id"], WS_B)

        conflict_cases = (
            ([[], [org_b]], [[default_a], [default_b]], None),
            ([[org_a_renamed], []], [[renamed_a]], None),
            (
                [[org_a_original], [org_b]],
                [[default_a, _ws_row("id-ws-extra", ORG_A, "Extra", 1)], [default_b]],
                None,
            ),
            (
                [[org_a_renamed], [org_b]],
                [[default_a], [default_b]],
                None,
            ),
        )
        for org_pages, ws_pages, created in conflict_cases:
            with self.subTest(org_pages=org_pages, ws_pages=ws_pages):
                with patch.object(
                    probe, "discover_organizations", side_effect=org_pages,
                ), patch.object(
                    probe, "discover_workspaces", side_effect=ws_pages,
                ), patch.object(
                    probe, "create_organization",
                    side_effect=AssertionError("conflict must not create"),
                ):
                    with self.assertRaises(probe.ProbeFailure) as caught:
                        probe._reconcile_journey_resources(
                            "synthetic-token", "admin", TASK_ID,
                        )
                self.assertEqual(caught.exception.code, "ACC01_PROBE_RESUME_CONFLICT")

        probe._validate_org_a_workspace_matrix(
            {"id": ORG_A, "name": ORG_A_RENAMED, "version": 3, "status": "suspended"},
            {"id": WS_A, "organizationId": ORG_A, "name": probe.RENAMED_WORKSPACE,
             "version": 4, "status": "active"},
            TASK_ID,
        )
        with self.assertRaises(probe.ProbeFailure) as caught:
            probe._validate_org_a_workspace_matrix(
                {"id": ORG_A, "name": ORG_A_RENAMED, "version": 3, "status": "suspended"},
                {"id": WS_A, "organizationId": ORG_A, "name": probe.DEFAULT_WORKSPACE,
                 "version": 1, "status": "active"},
                TASK_ID,
            )
        self.assertEqual(caught.exception.code, "ACC01_PROBE_RESUME_CONFLICT")

    def test_resumed_final_state_skips_mutations_and_writes_checkpoint(self):
        probe._set_trace("resume")
        org_a_state = {"id": ORG_A, "name": ORG_A_RENAMED, "version": 4, "status": "active"}
        ws_a_state = {
            "id": WS_A, "organizationId": ORG_A, "name": probe.RENAMED_WORKSPACE,
            "version": 4, "status": "active",
        }
        org_b_state = {"id": ORG_B, "name": ORG_B_NAME, "version": 1, "status": "active"}
        ws_b_state = {
            "id": WS_B, "organizationId": ORG_B, "name": probe.DEFAULT_WORKSPACE,
            "version": 1, "status": "active",
        }
        org_resource = _org_resource(ORG_A, ORG_A_RENAMED, 4, "active")
        ws_resource = {
            **_org_resource(ORG_A, probe.RENAMED_WORKSPACE, 4, "active", workspace=True),
            "workspaceId": WS_A,
        }

        def error(code):
            return {"error": {"code": code, "message": "Sanitized error."}}

        responses = [
            (404, [], error("not_found"), b"{}"),
            (404, [], error("not_found"), b"{}"),
            (404, [], error("not_found"), b"{}"),
            (400, [], error("invalid_request"), b"{}"),
            (403, [], error("forbidden"), b"{}"),
            (409, [], error("revision_conflict"), b"{}"),
            (401, [], error("unauthenticated"), b"{}"),
        ]
        with tempfile.TemporaryDirectory() as temporary:
            checkpoint = Path(temporary) / "durable-journey.json"
            with patch.object(probe, "read_secret_input", return_value="synthetic-password-123"), \
                    patch.object(probe, "login", side_effect=["token-1", "token-2"]), \
                    patch.object(
                        probe, "actions",
                        side_effect=[
                            {"organization.create"},
                            {"organization.update", "organization.suspend", "workspace.create"},
                            {"workspace.update"},
                            {"organization.create"},
                        ],
                    ), \
                    patch.object(
                        probe, "_reconcile_journey_resources",
                        return_value=(org_a_state, ws_a_state, org_b_state, ws_b_state),
                    ), \
                    patch.object(
                        probe, "discover_organizations",
                        side_effect=[
                            [{"organizationId": ORG_A, "name": ORG_A_RENAMED}],
                            [{"organizationId": ORG_B, "name": ORG_B_NAME}],
                        ],
                    ), \
                    patch.object(
                        probe, "discover_workspaces",
                        side_effect=[[{"workspaceId": WS_B}], [{"workspaceId": WS_A}]],
                    ), \
                    patch.object(
                        probe, "read_organization", side_effect=[org_resource, org_resource],
                    ), \
                    patch.object(
                        probe, "read_workspace", side_effect=[ws_resource, ws_resource],
                    ), \
                    patch.object(probe, "logout"), \
                    patch.object(probe, "request", side_effect=_response_sequence(*responses)), \
                    patch.object(
                        probe, "rename_organization",
                        side_effect=AssertionError("already renamed"),
                    ), \
                    patch.object(
                        probe, "rename_workspace",
                        side_effect=AssertionError("already renamed"),
                    ), \
                    patch.object(
                        probe, "lifecycle", side_effect=AssertionError("already final"),
                    ):
                token = probe._run_journey("admin", checkpoint, True, TASK_ID)
            self.assertEqual(token, "DURABLE_HTTP_JOURNEY_VERIFIED")
            self.assertTrue(checkpoint.is_file())
            state = json.loads(checkpoint.read_text("utf-8"))
            self.assertEqual(state["organizationVersion"], 4)
            self.assertEqual(state["workspaceVersion"], 4)
            skipped = {
                step["step"] for step in probe._TRACE.steps
                if step["status"] == "skipped"
            }
            self.assertTrue({
                "organization.rename.a", "workspace.rename.a",
                "workspace.suspend.a", "workspace.reactivate.a",
                "organization.suspend.a", "organization.reactivate.a",
            }.issubset(skipped))

    def test_restart_and_outage_probe_failure_classification(self):
        with patch.dict(os.environ, {"NEXUS_DEMO_TASK_ID": TASK_ID}):
            with tempfile.TemporaryDirectory() as temporary:
                checkpoint = Path(temporary) / "durable-journey.json"
                probe._write_checkpoint(checkpoint, _valid_checkpoint())

                probe._set_trace("restart")
                with patch.object(
                    probe, "request",
                    side_effect=_response_call(503, [], None, b""),
                ), patch.object(
                    probe, "read_secret_input",
                    side_effect=AssertionError("must fail before password prompt"),
                ):
                    with self.assertRaises(probe.ProbeFailure) as caught:
                        probe.verify_checkpoint("admin", checkpoint, "restart")
                self.assertEqual(caught.exception.category, "persistence_failure")
                self.assertEqual(probe._TRACE.failed_step, "restart.readiness")

                probe._set_trace("restart")
                responses = [
                    (200, [], None, b"{}"),
                    (
                        200, _login_headers(),
                        {"principalId": "admin", "principalType": "human-user",
                         "displayName": "Synthetic Admin", "status": "active", "version": 1},
                        b"{}",
                    ),
                    (
                        200, [],
                        _org_resource(ORG_A, ORG_A_NAME, 2, "active"),
                        b"{}",
                    ),
                ]
                with patch.object(
                    probe, "request", side_effect=_response_sequence(*responses),
                ), patch.object(
                    probe, "read_secret_input", return_value="synthetic-password-123",
                ):
                    with self.assertRaises(probe.ProbeFailure) as caught:
                        probe.verify_checkpoint("admin", checkpoint, "restart")
                self.assertEqual(caught.exception.code, "ACC01_PROBE_PERSISTED_ORGANIZATION_MISMATCH")
                self.assertEqual(caught.exception.category, "validation_assertion")
                self.assertEqual(probe._TRACE.failed_step, "restart.organization.read")

                probe._set_trace("journey")
                with patch.object(
                    probe, "request", side_effect=_response_call(200, [], None, b""),
                ), contextlib.redirect_stderr(io.StringIO()):
                    self.assertEqual(probe.main(["unavailable", "--checkpoint", "unused"]), 1)
                self.assertEqual(probe._TRACE.failed_step, "outage.readiness")

    def test_owner_validation_orchestration_and_probe_source_guards(self):
        script = (ROOT / "scripts/acc01-owner-validation.ps1").read_text("utf-8")
        probe_source = (ROOT / "scripts/acc01_durable_probe.py").read_text("utf-8")
        for token in (
            "function Invoke-Probe", "--evidence", "probeEvidence",
            "Add-SkippedResult", "existing_app_ready", "Test-AppReady",
            "Invoke-DurableHTTP -Resume", "outageFailure",
            "Always restore the verified task-owned PostgreSQL container",
            "outage-start-postgres", "restart-state-verification",
            "outage-fail-closed", "outage-recovery-verification",
        ):
            self.assertIn(token, script)
        self.assertNotIn("Durable journey checkpoint already exists", script)
        for token in (
            "read_secret_input", "rstrip(\"\\r\\n\")", "ProbeTrace",
            "ProbeFailure", "ACC01_PROBE_CONTRACT_MISMATCH",
            "ACC01_PROBE_RESUME_CONFLICT", "DURABLE_HTTP_JOURNEY_ALREADY_VERIFIED",
            "getpass.getpass", "expect(status, 401, \"revoked session denial\")",
            "expect(status, 409, \"stale revision conflict\")",
        ):
            self.assertIn(token, probe_source)


if __name__ == "__main__":
    unittest.main()

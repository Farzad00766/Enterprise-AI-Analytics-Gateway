"""H08/018 Browser journey RCA, diagnostics, readiness and targeted Owner tests.

Synthetic fixtures, local loopback HTTP servers and temporary approved evidence
only. No Docker, live PostgreSQL/SQL, runtime process, real Browser, real Owner
credential, external network or preserved target is accessed.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import iam_p01_authorization_successor as authorization_successor  # noqa: E402
import iam_p01_h08_live_harness as live_harness  # noqa: E402
import iam_p01_permission_successor as permission_successor  # noqa: E402
from eaag_domain.errors import AuthorizationDenied  # noqa: E402
from isolated_validation import plan  # noqa: E402

PWSH = shutil.which("pwsh")
NODE = ROOT / ".tools" / "node-v26.15.0-verified" / "node.exe"
CONTRACT_MODULE = ROOT / "scripts" / "iam-p01-browser-contract.mjs"
BROWSER_VALIDATOR = ROOT / "scripts" / "iam-p01-browser-validation.mjs"
READINESS_HELPER = ROOT / "scripts" / "iam_p01_browser_readiness.py"
TARGETED_BROWSER_RUNNER = ROOT / "scripts" / "iam-p01-h08-browser-targeted-owner.ps1"
TARGETED_BROWSER_HARNESS = (
    ROOT / "tests" / "identity" / "iam_p01_h08_018_browser_targeted_harness.ps1"
)
H08_017_ARCHIVE = ROOT / "docs" / "acc01-iam-p01-h08-017-source-delta.json"
CURRENT_MANIFEST = ROOT / "docs" / "acc01-iam-p01-source-delta.json"
FAILED_H08_017_RUN = "nexus-val-49398973d03144cf97312d6dd53da0a3"
H08_017_CANDIDATE = (
    "118b03804b0614045acf913ef38ccc0eb8283364e5d806c507cf9fa854f86ef9"
)
CANARY = "SYNTHETIC-H08-018-CANARY-NEVER-DISCLOSE-0123456789"
EXPECTED_CHECKS = [
    "login",
    "users-heading",
    "seven-sections",
    "platform-directory-state-or-denied-honest",
    "create-user-dialog-receipt",
    "reload-stable-initialization",
    "shell-six-groups-twenty-three-entries",
    "no-credential-marker-in-dom",
]
FROZEN_MIGRATIONS = {
    "acc01_001_runtime_reads.sql":
        "f35da44b2399558cbec0498bf67391644d6f8a39f159d1da012bc7e5e9e06a3f",
    "acc01_002_membership_execute.sql":
        "77f4aa4144c335d4dd66408929c9ea2bc79b1a131dd6e35320e5f28964402486",
    "acc01_003_organization_hierarchy.sql":
        "d8c806ecb421fe877709e242ed689cb86efbab91e1e71a9a4d19ebe2afc44067",
    "acc01_004_workspace_initial_administration.sql":
        "4afb9f94420222ef43a3ffbb463119f0905f5707416b785d54809c98672325e0",
    "acc01_005_principal_discovery.sql":
        "dfdd012e1865268636c2f039c3db3ec811c1a91ddb44ead2bac0281812ce776d",
    "acc01_006_iam_p01_primitives.sql":
        "62eb5dc2be0b02fa2c17438c54625f7004de94814e56d451774934afb38407f1",
    "acc01_007_iam_p01_permission_boundary.sql":
        "40bd174620eb59f9ccb6a4c19da973758734d4b1de78bbbfaaf7b90fbdfb8ceb",
    "acc01_008_iam_p01_authorization_closure.sql":
        "75dc104f0e7c790b16962affc503b55958f7b51c133e26b182868a3d3a7e400f",
}


def _approved_temp_root():
    approved = Path(os.environ["LOCALAPPDATA"]) / "Temp" / "opencode"
    approved.mkdir(parents=True, exist_ok=True)
    return approved


def _node_json(code, stdin=None, timeout=30):
    completed = subprocess.run(
        [str(NODE), "--input-type=module", "-e", code],
        input=stdin, capture_output=True, timeout=timeout, cwd=str(ROOT),
    )
    stderr = completed.stderr.decode("utf-8", "replace")
    assert completed.returncode == 0, stderr
    return json.loads(completed.stdout.decode("utf-8")), stderr


class H08_018BrowserContractNodeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not NODE.is_file():
            raise AssertionError("pinned Node executable is required")

    def test_navigation_login_form_and_diagnostic_contract_classification(self):
        url = CONTRACT_MODULE.resolve().as_uri()
        driver = (
            'import * as c from "' + url + '";\n'
            "const out = {};\n"
            "out.contentTypes = ['text/html; charset=utf-8','application/json','text/javascript',"
            "'text/css','font/woff2','image/png','text/plain','',null].map(c.classifyContentType);\n"
            "out.routes = [c.classifyRoutePath('/login'), c.classifyRoutePath('/users?x=secret'),"
            " c.classifyUrlRoute('http://127.0.0.1:1/login?token=secret','http://127.0.0.1:1'),"
            " c.classifyUrlRoute('http://example.invalid/login','http://127.0.0.1:1')];\n"
            "out.nav404 = c.classifyNavigationResult({status:404,mimeType:'application/json',"
            "expectedRoute:'/login',observedRoute:'/login',readyState:'complete'});\n"
            "out.navType = c.classifyNavigationResult({status:200,mimeType:'text/plain',"
            "expectedRoute:'/login',observedRoute:'/login',readyState:'complete'});\n"
            "out.navRoute = c.classifyNavigationResult({status:200,mimeType:'text/html',"
            "expectedRoute:'/login',observedRoute:'/overview',readyState:'complete',"
            "redirected:true});\n"
            "out.navReady = c.classifyNavigationResult({status:200,mimeType:'text/html',"
            "expectedRoute:'/login',observedRoute:'/login',readyState:'loading',timedOut:true});\n"
            "out.navError = c.classifyNavigationResult({status:null,mimeType:'',"
            "expectedRoute:'/login',observedRoute:'invalid',readyState:'unknown',"
            "navigationError:true});\n"
            "out.navOk = c.classifyNavigationResult({status:200,mimeType:'text/html',"
            "expectedRoute:'/login',observedRoute:'/login',readyState:'complete'});\n"
            "out.loginMissing = c.classifyLoginFormResult({selectorPresence:{},"
            "rootRendered:true,failedAssetCount:0,javascriptErrorCount:0,loginReady:false});\n"
            "out.loginFrontend = c.classifyLoginFormResult({selectorPresence:{},"
            "rootRendered:false,failedAssetCount:0,javascriptErrorCount:0,loginReady:false});\n"
            "out.loginMismatch = c.classifyLoginFormResult({selectorPresence:{'login.form':true},"
            "rootRendered:true,formPresent:true,failedAssetCount:0,javascriptErrorCount:0,"
            "loginReady:false});\n"
            "out.loginReadyTimeout = c.classifyLoginFormResult({selectorPresence:{"
            "'login.form':true,'login.username':true,'login.password':true,'login.submit':true},"
            "rootRendered:true,formPresent:true,failedAssetCount:0,javascriptErrorCount:0,"
            "loginReady:false});\n"
            "out.loginAssets = c.classifyLoginFormResult({selectorPresence:{},rootRendered:true,"
            "failedAssetCount:2,javascriptErrorCount:0,loginReady:false});\n"
            "out.loginJs = c.classifyLoginFormResult({selectorPresence:{},rootRendered:true,"
            "failedAssetCount:0,javascriptErrorCount:2,loginReady:false});\n"
            "out.loginOk = c.classifyLoginFormResult({selectorPresence:{},rootRendered:true,"
            "failedAssetCount:0,javascriptErrorCount:0,loginReady:true});\n"
            "out.diag = c.buildDiagnosticsDocument({status:'failed',"
            "failureClassification:'HTTP_RESPONSE_FAILED',failedCheckId:'journey.navigation.http',"
            "runId:'nexus-val-' + '7'.repeat(32),candidateSha256:'a'.repeat(64),"
            "installedRevision:'acc01_008',journeyPhase:'navigation',expectedRoute:'/login',"
            "observedRoute:'/login',loopbackOrigin:'http://127.0.0.1:8563',httpStatus:404,"
            "contentTypeClass:'json',documentReadiness:'complete',"
            "expectedSelectorIds:['login.username','not-allowed'],"
            "selectorPresence:{'login.username':true,'not-allowed':true},failedAssetCount:5000,"
            "javascriptErrorCount:5000,errorCategories:['http_4xx','unexpected_content_type',"
            "'raw-sensitive-category'],elapsedMs:9999999,timeoutCategory:'none',"
            "completedCheckIds:['login','login','bad-check'],browserExecutableSupplied:true,"
            "browserExecutableName:'msedge.exe',validatorExitCode:1,browserProcessExited:false,"
            "browserProcessExitCode:null, rawBody:'SECRET-BODY', rawUrl:'/x?secret=1'});\n"
            "out.inventory = c.EXPECTED_CHECK_IDS;\n"
            "out.inventoryOk = c.isExpectedJourneyInventory(c.EXPECTED_CHECK_IDS);\n"
            "out.inventoryPartial = c.isExpectedJourneyInventory("
            "c.EXPECTED_CHECK_IDS.slice(0,7));\n"
            "out.inventoryDuplicate = c.isExpectedJourneyInventory("
            "[...c.EXPECTED_CHECK_IDS.slice(0,7),c.EXPECTED_CHECK_IDS[0]]);\n"
            "out.predicates = c.journeyPredicates(['login']);\n"
            "console.log(JSON.stringify(out));\n"
        )
        out, stderr = _node_json(driver)
        self.assertEqual(out["contentTypes"], [
            "html", "json", "javascript", "css", "font", "image", "text", "missing", "missing",
        ])
        self.assertEqual(out["routes"][0], "/login")
        self.assertIn(out["routes"][1], {"other", "invalid"})
        self.assertEqual(out["routes"][2], "/login")
        self.assertEqual(out["routes"][3], "off_origin")
        self.assertEqual(out["nav404"]["classification"], "HTTP_RESPONSE_FAILED")
        self.assertEqual(out["nav404"]["checkId"], "journey.navigation.http")
        self.assertEqual(out["nav404"]["httpStatus"], 404)
        self.assertEqual(out["nav404"]["contentTypeClass"], "json")
        self.assertEqual(set(out["nav404"]["errorCategories"]), {
            "http_4xx", "unexpected_content_type",
        })
        self.assertEqual(out["navType"]["classification"], "UNEXPECTED_CONTENT_TYPE")
        self.assertEqual(out["navRoute"]["classification"], "UNEXPECTED_ROUTE_OR_REDIRECT")
        self.assertIn("redirect", out["navRoute"]["errorCategories"])
        self.assertEqual(out["navReady"]["classification"], "DOM_READINESS_TIMEOUT")
        self.assertEqual(out["navReady"]["timeoutCategory"], "document_readiness_timeout")
        self.assertEqual(out["navError"]["classification"], "NAVIGATION_FAILED")
        self.assertIsNone(out["navOk"]["classification"])
        self.assertEqual(out["loginMissing"]["classification"], "LOGIN_FORM_MISSING")
        self.assertEqual(out["loginMissing"]["checkId"], "journey.login-form")
        self.assertEqual(out["loginFrontend"]["classification"], "FRONTEND_UNAVAILABLE")
        self.assertEqual(out["loginMismatch"]["classification"], "LOGIN_FORM_SELECTOR_MISMATCH")
        self.assertEqual(out["loginMismatch"]["checkId"], "journey.login-form.selector")
        self.assertEqual(out["loginReadyTimeout"]["classification"], "DOM_READINESS_TIMEOUT")
        self.assertEqual(out["loginAssets"]["classification"], "STATIC_ASSET_LOADING_FAILED")
        self.assertEqual(out["loginJs"]["classification"], "JAVASCRIPT_INITIALIZATION_FAILED")
        self.assertIsNone(out["loginOk"]["classification"])
        diag = out["diag"]
        self.assertEqual(diag["schemaVersion"], "iam-p01-browser-validation-diagnostics-v1")
        self.assertEqual(diag["stage"], "Browser")
        self.assertEqual(diag["httpStatus"], 404)
        self.assertEqual(diag["contentTypeClass"], "json")
        self.assertEqual(diag["expectedSelectorIds"], ["login.username"])
        self.assertTrue(diag["selectorPresence"]["login.username"])
        self.assertNotIn("not-allowed", diag["selectorPresence"])
        self.assertEqual(diag["failedAssetCount"], 999)
        self.assertEqual(diag["javascriptErrorCount"], 999)
        self.assertEqual(diag["elapsedMs"], 999999)
        self.assertEqual(diag["completedCheckIds"], ["login"])
        self.assertEqual(diag["completedCheckCount"], 1)
        self.assertEqual(diag["checksCompleted"], 1)
        self.assertEqual(diag["errorCategories"], ["http_4xx", "unexpected_content_type"])
        self.assertTrue(diag["redaction"]["rawDomOrRequestBodyExcluded"])
        self.assertFalse(diag["redaction"]["credentialValuesIncluded"])
        self.assertFalse(diag["productionAllowed"])
        self.assertFalse(diag["acceptanceGranted"])
        serialized = json.dumps(diag)
        self.assertNotIn("SECRET-BODY", serialized)
        self.assertNotIn("secret=1", serialized)
        self.assertNotIn("raw-sensitive-category", serialized)
        self.assertEqual(out["inventory"], EXPECTED_CHECKS)
        self.assertTrue(out["inventoryOk"])
        self.assertFalse(out["inventoryPartial"])
        self.assertFalse(out["inventoryDuplicate"])
        self.assertTrue(out["predicates"]["login"])
        self.assertFalse(out["predicates"]["seven-sections"])
        self.assertNotIn("SECRET-BODY", stderr)

    def test_actual_validator_writes_extended_sanitized_diagnostics(self):
        with tempfile.TemporaryDirectory(
            prefix="h08 018 validator ", dir=_approved_temp_root(),
        ) as directory:
            base = Path(directory)
            output = base / "evidence with spaces"
            output.mkdir()
            browser = base / "synthetic browser with spaces.exe"
            browser.write_text("not a real browser", encoding="utf-8")
            completed = subprocess.run(
                [
                    str(NODE), str(BROWSER_VALIDATOR), "--owner-run",
                    "--browser", str(browser), "--base-url", "http://127.0.0.1:1",
                    "--account", "synthetic-account", "--output", str(output),
                    "--run-id", "nexus-val-" + "7" * 32,
                    "--candidate-sha256", "a" * 64,
                    "--installed-revision", "acc01_008",
                ],
                input=(CANARY + "\n").encode("utf-8"),
                capture_output=True, timeout=30, cwd=str(ROOT),
            )
            self.assertEqual(completed.returncode, 1, completed.stderr)
            self.assertEqual(completed.stdout, b"")
            self.assertNotIn(CANARY.encode(), completed.stderr)
            diagnostics = json.loads(
                (output / "browser-validation-diagnostics.json").read_text("utf-8"),
            )
            journey = json.loads(
                (output / "browser-journeys.json").read_text("utf-8"),
            )
            self.assertEqual(diagnostics["failureClassification"], "BROWSER_LAUNCH_FAILED")
            self.assertEqual(diagnostics["failedCheckId"], "browser.spawn")
            self.assertEqual(diagnostics["installedRevision"], "acc01_008")
            self.assertEqual(diagnostics["browserExecutableName"],
                             "synthetic browser with spaces.exe")
            self.assertIn("errorCategories", diagnostics)
            self.assertIn("selectorPresence", diagnostics)
            self.assertTrue(diagnostics["redaction"]["rawDomOrRequestBodyExcluded"])
            self.assertEqual(journey["status"], "failed")
            self.assertEqual(journey["expectedChecks"], EXPECTED_CHECKS)
            for path in (output / "browser-journeys.json",
                         output / "browser-validation-diagnostics.json"):
                self.assertNotIn(CANARY, path.read_text("utf-8"))
            self.assertIn("browserProcessExited", diagnostics["safeProcessExit"])
            self.assertIn("browserProcessExitCode", diagnostics["safeProcessExit"])

    def test_source_wiring_matches_actual_frontend_contract_and_console_fix(self):
        validator = BROWSER_VALIDATOR.read_text("utf-8")
        contract = CONTRACT_MODULE.read_text("utf-8")
        runner = (ROOT / "scripts" / "acc01-iam-p01-owner-validation.ps1").read_text(
            "utf-8",
        )
        owner = (ROOT / "scripts" / "iam-p01-h08-owner.ps1").read_text("utf-8")
        isolated = (ROOT / "scripts" / "iam-p01-isolated-owner.ps1").read_text(
            "utf-8",
        )
        login = (ROOT / "apps/web-console/src/features/identity/LoginPage.tsx").read_text(
            "utf-8",
        )
        app = (ROOT / "apps/web-console/src/App.tsx").read_text("utf-8")
        users = (ROOT / "apps/web-console/src/features/iam/UsersPage.tsx").read_text(
            "utf-8",
        )
        sidebar = (ROOT / "apps/web-console/src/app/Sidebar.tsx").read_text("utf-8")
        navigation = (ROOT / "apps/web-console/src/app/navigation.ts").read_text("utf-8")
        self.assertIn('<Route path="/login" element={<LoginPage />} />', app)
        self.assertIn('name="username"', login)
        self.assertIn('name="password"', login)
        self.assertIn('button[type="submit"]', login)
        self.assertIn("Create platform identity", users)
        self.assertIn("Confirm operation", users)
        self.assertIn("form.querySelectorAll(':scope > label > input')",
                      validator)
        self.assertNotIn("document.querySelectorAll('nav[aria-label] button')", validator)
        self.assertIn("main#main-content section > nav button", validator)
        self.assertIn("[data-nexus-sidebar] [data-nav-group]", validator)
        self.assertIn("[data-nexus-sidebar] a[data-availability]", validator)
        self.assertIn('data-nexus-sidebar', sidebar)
        self.assertIn('data-nav-group', sidebar)
        self.assertIn('data-availability', sidebar)
        self.assertEqual(navigation.count('id: "'), 6)
        self.assertEqual(navigation.count('item("'), 23)
        self.assertEqual(navigation.count('labelKey: "nav.groups'), 6)
        self.assertIn('id: "platform"', navigation)
        self.assertIn('id: "operations"', navigation)
        self.assertIn("Network.enable", validator)
        self.assertIn("Network.responseReceived", validator)
        self.assertIn("Runtime.exceptionThrown", validator)
        self.assertIn("classifyNavigationResult", validator)
        self.assertIn("classifyLoginFormResult", validator)
        self.assertIn("EXPECTED_CHECK_IDS", contract)
        self.assertIn("rawDomOrRequestBodyExcluded", contract)
        self.assertIn("--installed-revision", runner)
        self.assertIn("--installed-revision", validator)
        self.assertIn("apps\\web-console\\dist", owner)
        self.assertIn("Built Frontend console serving directory required", owner)
        self.assertIn(
            "Browser validation requires runtime started with a built Frontend serving directory.",
            isolated,
        )
        targeted_source = TARGETED_BROWSER_RUNNER.read_text("utf-8")
        self.assertNotIn("-Stage 'Cleanup'", targeted_source)
        self.assertNotIn("-Stage 'Seal'", targeted_source)


class _ReadinessHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        status, content_type, body = self.server.responder(path)
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_args):
        return


class H08_018ReadinessHelperTests(unittest.TestCase):
    def _console(self, base):
        directory = base / "console dist"
        (directory / "assets").mkdir(parents=True)
        index = (
            b'<!doctype html><html><body><div id="root"></div>'
            b'<script type="module" src="/assets/app.js"></script>'
            b'<link rel="stylesheet" href="/assets/app.css"></body></html>'
        )
        (directory / "index.html").write_bytes(index)
        (directory / "assets" / "app.js").write_bytes(b"console.log('synthetic');")
        (directory / "assets" / "app.css").write_bytes(b"body{}")
        return directory, index

    def _run_dir(self, base, port, console, *, candidate="a" * 64,
                 ownership_candidate=None, state_console=None):
        run_id = "nexus-val-" + "7" * 32
        run = base / run_id
        credentials = run / "credentials"
        credentials.mkdir(parents=True)
        for name in ("eaag_s03_identity", "eaag_fp005_management",
                     "eaag_fp005_operator"):
            (credentials / name).write_text("dummy-not-used", encoding="utf-8")
        attestation = {
            "schemaVersion": "iam-p01-isolated-attestation-v1",
            "profile": "nexus-isolated-validation-v1",
            "taskId": run_id,
            "database": "nexus_val_" + "7" * 32,
            "port": 32775,
            "clusterId": "12345678901234567",
            "marker": "nexus-validation:" + run_id,
            "revision": "acc01_008",
            "candidateSha256": candidate,
            "productionAllowed": False,
        }
        ownership = {
            "schemaVersion": "isolated-integration-v1",
            "authorization": "ORG-R05-H02-OWNER-AUTH-001",
            "runId": run_id,
            "candidateSha256": ownership_candidate or candidate,
            "revision": "acc01_008",
            "clusterId": "12345678901234567",
            "database": attestation["database"],
            "marker": attestation["marker"],
            "productionAllowed": False,
        }
        state = {
            "schemaVersion": "iam-p01-isolated-runtime-process-v1",
            "pid": os.getpid(),
            "port": port,
            "running": True,
            "taskId": run_id,
            "database": attestation["database"],
            "marker": attestation["marker"],
            "revision": "acc01_008",
            "consoleDirectory": str(state_console if state_console is not None else console),
        }
        for name, document in (
            ("attestation.json", attestation),
            ("ownership.json", ownership),
            ("runtime-process.json", state),
        ):
            (run / name).write_text(json.dumps(document), encoding="utf-8")
        return run

    def _cases(self):
        def responder_factory(base_console_index, overrides=None):
            overrides = overrides or {}

            def respond(path):
                if path == "/api/v1/health/live":
                    return 200, "application/json", b'{"status":"alive"}'
                if path == "/api/v1/health/ready":
                    return 200, "application/json", b'{"status":"ready"}'
                if path == "/login":
                    return overrides.get("login", (200, "text/html; charset=utf-8",
                                                   base_console_index))
                if path == "/assets/app.js":
                    return overrides.get("js", (200, "text/javascript; charset=utf-8",
                                                b"console.log('synthetic');"))
                if path == "/assets/app.css":
                    return overrides.get("css", (200, "text/css; charset=utf-8", b"body{}"))
                return 404, "text/plain; charset=utf-8", b"not found"
            return respond
        return responder_factory

    def test_readiness_success_and_binding(self):
        with tempfile.TemporaryDirectory(
            prefix="h08 018 readiness ok ", dir=_approved_temp_root(),
        ) as directory:
            base = Path(directory)
            console, index = self._console(base)
            server = ThreadingHTTPServer(("127.0.0.1", 0), _ReadinessHandler)
            server.responder = self._cases()(index)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                run = self._run_dir(base, server.server_address[1], console)
                output = base / "out.json"
                env = os.environ.copy()
                env["PYTHONPATH"] = os.pathsep.join([str(ROOT / "scripts")])
                completed = subprocess.run(
                    [
                        sys.executable, "-B", str(READINESS_HELPER), "--owner-run",
                        "--directory", str(run), "--console-directory", str(console),
                        "--output", str(output), "--timeout", "3",
                    ],
                    capture_output=True, text=True, encoding="utf-8", timeout=30,
                    cwd=str(ROOT), env=env,
                )
                text = output.read_text("utf-8")
                document = json.loads(text)
            finally:
                server.shutdown()
                server.server_close()
            self.assertEqual(completed.returncode, 0, completed.stderr + text)
            self.assertEqual(document["schemaVersion"], "iam-p01-browser-readiness-v1")
            self.assertEqual(document["status"], "passed")
            self.assertEqual(document["runId"], run.name)
            self.assertEqual(document["candidateSha256"], "a" * 64)
            self.assertTrue(document["backendReadiness"]["passed"])
            self.assertTrue(document["frontendReadiness"]["passed"])
            self.assertTrue(document["frontendReadiness"]["consoleDirectoryMatches"])
            self.assertTrue(document["frontendReadiness"]["indexMatches"])
            self.assertEqual(document["frontendReadiness"]["assetsServed"], 2)
            self.assertTrue(document["frontendReadiness"]["assetIdentityVerified"])
            self.assertFalse(document["productionAllowed"])
            self.assertFalse(document["runtimeAcceptanceGranted"])
            self.assertFalse(document["engineeringAcceptanceGranted"])
            self.assertFalse(document["redaction"]["rawHtmlExcluded"] is False)
            self.assertNotIn("<html", text)
            self.assertNotIn("dummy-not-used", text)

    def test_readiness_failures_are_classified_without_raw_content(self):
        cases = (
            ("state-mismatch", {"state_console": "elsewhere"}, {},
             "FRONTEND_UNAVAILABLE", "frontend.serving-directory", 1),
            ("unexpected-type", {}, {"login": (200, "application/json", b"{}")},
             "UNEXPECTED_CONTENT_TYPE", "frontend.login-content-type", 1),
            ("http-404-json", {}, {"login": (404, "application/json",
                                               b'{"error":"not found"}')},
             "HTTP_RESPONSE_FAILED", "frontend.login-http", 1),
            ("asset-failure", {}, {"js": (404, "text/plain", b"missing")},
             "STATIC_ASSET_LOADING_FAILED", "frontend.assets", 1),
            ("serving-mismatch", {},
             {"login": (200, "text/html; charset=utf-8",
                        b'<html><div id="root"></div>'
                        b'<script src="/assets/app.js"></script>'
                        b'<link rel="stylesheet" href="/assets/app.css"></body></html>')},
             "FRONTEND_UNAVAILABLE", "frontend.serving-mismatch", 1),
            ("backend-not-ready", {},
             {"login": (200, "text/html; charset=utf-8", b"")},
             "BACKEND_UNAVAILABLE", "readiness.backend", 1),
        )
        for name, run_kwargs, overrides, classification, check_id, code in cases:
            with self.subTest(name=name), tempfile.TemporaryDirectory(
                prefix="h08 018 readiness fail ", dir=_approved_temp_root(),
            ) as directory:
                base = Path(directory)
                console, index = self._console(base)
                responder = self._cases()(index, overrides)
                original_respond = responder

                def respond(path, original=original_respond, override=overrides,
                            expected_class=classification):
                    if path == "/api/v1/health/ready" and override.get("backend") == "fail":
                        return 503, "application/json", b'{"status":"not_ready"}'
                    if path == "/api/v1/health/ready" and expected_class == "BACKEND_UNAVAILABLE":
                        return 503, "application/json", b'{"status":"not_ready"}'
                    return original(path)
                server = ThreadingHTTPServer(("127.0.0.1", 0), _ReadinessHandler)
                server.responder = respond
                thread = threading.Thread(target=server.serve_forever, daemon=True)
                thread.start()
                try:
                    run = self._run_dir(base, server.server_address[1], console,
                                        **run_kwargs)
                    output = base / "out.json"
                    env = os.environ.copy()
                    env["PYTHONPATH"] = str(ROOT / "scripts")
                    completed = subprocess.run(
                        [
                            sys.executable, "-B", str(READINESS_HELPER),
                            "--owner-run", "--directory", str(run),
                            "--console-directory", str(console),
                            "--output", str(output), "--timeout", "3",
                        ],
                        capture_output=True, text=True, encoding="utf-8",
                        timeout=30, cwd=str(ROOT), env=env,
                    )
                    text = output.read_text("utf-8")
                    document = json.loads(text)
                finally:
                    server.shutdown()
                    server.server_close()
                self.assertEqual(completed.returncode, code, completed.stderr)
                self.assertEqual(document["status"], "failed")
                self.assertEqual(document["failureClassification"], classification)
                self.assertEqual(document["failedCheckId"], check_id)
                self.assertFalse(document["productionAllowed"])
                self.assertFalse(document["engineeringAcceptanceGranted"])
                self.assertNotIn("<html", text)
                self.assertNotIn("not found", text)
                self.assertNotIn("missing", text)
                if classification == "FRONTEND_UNAVAILABLE" and name == "state-mismatch":
                    self.assertTrue(document["backendReadiness"]["passed"])

    def test_ownership_binding_mismatch_and_fresh_output_refusal(self):
        with tempfile.TemporaryDirectory(
            prefix="h08 018 readiness bind ", dir=_approved_temp_root(),
        ) as directory:
            base = Path(directory)
            console, index = self._console(base)
            server = ThreadingHTTPServer(("127.0.0.1", 0), _ReadinessHandler)
            server.responder = self._cases()(index)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                run = self._run_dir(base, server.server_address[1], console,
                                    candidate="b" * 64,
                                    ownership_candidate="c" * 64)
                output = base / "out.json"
                env = os.environ.copy()
                env["PYTHONPATH"] = str(ROOT / "scripts")
                completed = subprocess.run(
                    [
                        sys.executable, "-B", str(READINESS_HELPER), "--owner-run",
                        "--directory", str(run), "--console-directory", str(console),
                        "--output", str(output), "--timeout", "3",
                    ],
                    capture_output=True, text=True, encoding="utf-8", timeout=30,
                    cwd=str(ROOT), env=env,
                )
                document = json.loads(output.read_text("utf-8"))
                self.assertEqual(completed.returncode, 1)
                self.assertEqual(document["failureClassification"], "UNEXPECTED_FAILURE")
                self.assertEqual(document["failedCheckId"], "readiness.ownership-binding")
                output.write_text("existing", encoding="utf-8")
                refused = subprocess.run(
                    [
                        sys.executable, "-B", str(READINESS_HELPER), "--owner-run",
                        "--directory", str(run), "--console-directory", str(console),
                        "--output", str(output), "--timeout", "3",
                    ],
                    capture_output=True, text=True, encoding="utf-8", timeout=30,
                    cwd=str(ROOT), env=env,
                )
                self.assertNotEqual(refused.returncode, 0)
                self.assertEqual(output.read_text("utf-8"), "existing")
                self.assertIn("Browser readiness refused", refused.stderr)
            finally:
                server.shutdown()
                server.server_close()


class H08_018TargetedRunnerAndPreservationTests(unittest.TestCase):
    def test_offline_targeted_browser_orchestration_harness(self):
        if not PWSH:
            self.fail("pwsh is required for targeted Browser orchestration harness")
        completed = subprocess.run(
            [PWSH, "-NoProfile", "-File", str(TARGETED_BROWSER_HARNESS)],
            capture_output=True, text=True, encoding="utf-8", timeout=300,
            cwd=str(ROOT),
        )
        self.assertEqual(completed.returncode, 0,
                         completed.stderr + completed.stdout)
        report = json.loads(completed.stdout)
        self.assertEqual(report["schemaVersion"],
                         "iam-p01-h08-018-browser-targeted-offline-harness-v1")
        self.assertEqual(report["status"], "passed")
        self.assertTrue(report["syntheticFixturesOnly"])
        self.assertFalse(report["realBrowserJourneyValidated"])
        self.assertFalse(report["productionAllowed"])
        self.assertFalse(report["engineeringAcceptanceGranted"])
        expected = {
            "successfulSyntheticJourneyOrchestration",
            "freshParentEnforcement",
            "candidateManifestMismatch",
            "mandatorySourceGateFailure",
            "preparationFailurePreserved",
            "approvalRejection",
            "missingFrontendBuild",
            "incorrectFrontendServingDirectory",
            "backendReadyFrontendUnavailable",
            "unexpectedContentType",
            "missingLoginForm",
            "selectorMismatch",
            "readinessTimeout",
            "browserProcessFailure",
            "failureInLaterJourney",
            "emptyJourneyInventoryRejected",
            "partialJourneyInventoryRejected",
            "duplicateJourneyInventoryRejected",
            "mismatchedJourneyInventoryRejected",
            "malformedDiagnosticsRejected",
            "runCandidateRevisionMismatchRejected",
            "credentialRedaction",
            "evidenceRegistrationOnFailure",
            "authoritativeNonzeroExit",
            "noAutomaticRetryAdoptionCleanupOrReuse",
        }
        self.assertEqual(set(report["results"]), expected)
        for name, value in report["results"].items():
            self.assertIs(value, True, name)

    def test_targeted_runner_cli_is_owner_gated_and_source_contract_complete(self):
        source = TARGETED_BROWSER_RUNNER.read_text("utf-8")
        for fragment in (
            "Invoke-BrowserTargetedOwnerWorkflow",
            "Assert-TargetedOwnerCandidateManifest",
            "AuthorizationCatalog", "SQLRegression", "AuditReview",
            "FrontendBuild", "FrontendArtifacts", "FrontendServing",
            "BrowserReadiness", "Invoke-IsolatedOwnerCapture",
            "Get-StageSuccessEvidenceDirectoryFromStdout",
            "Get-StageFailureEvidenceFromStderr",
            "iam-p01-h08-targeted-browser-validation-v1",
            "iam-p01-h08-018-browser-targeted-owner-v1",
            "exactExpectedBrowserJourneyInventory",
            "actualCompletedBrowserJourneyInventory",
            "perJourneySuccessPredicates",
            "authenticationAndAuthorizationEvidence",
            "diagnosticsPath", "diagnosticsSha256",
            "liveExecuted", "syntheticProcessOnly",
            "fullOwnerValidationSubstituted = $false",
            "engineeringAcceptanceGranted = $false",
            "productionAllowed = $false",
            "automaticRetry = $false",
            "automaticAdoption = $false",
            "automaticCleanup = $false",
            "targetedTargetReusableForFullValidation = $false",
            "Missing Frontend build artifacts",
            "Incorrect Frontend serving directory",
            "Write-VerbatimJsonEvidence",
        ):
            self.assertIn(fragment, source)
        self.assertNotIn("-Stage 'Cleanup'", source)
        self.assertNotIn("-Stage 'Seal'", source)
        if PWSH:
            completed = subprocess.run(
                [PWSH, "-NoProfile", "-File", str(TARGETED_BROWSER_RUNNER)],
                capture_output=True, text=True, encoding="utf-8", timeout=60,
                cwd=str(ROOT),
            )
            self.assertNotEqual(completed.returncode, 0)
            self.assertIn("OwnerRun required", completed.stderr + completed.stdout)

    def test_manifest_preservation_denylist_and_migration_integrity(self):
        self.assertEqual(
            hashlib.sha256(H08_017_ARCHIVE.read_bytes()).hexdigest(),
            H08_017_CANDIDATE,
        )
        archive = json.loads(H08_017_ARCHIVE.read_text("utf-8"))
        self.assertEqual(archive["schemaVersion"], "iam-p01-h08-017-source-v1")
        self.assertEqual(archive["totalTaskPaths"], 222)
        manifest = json.loads(CURRENT_MANIFEST.read_text("utf-8"))
        self.assertEqual(manifest["schemaVersion"], "iam-p01-h08-018-source-v1")
        self.assertEqual(
            manifest["status"],
            "IAM-P01-H08-018_OFFLINE_VALIDATED_PENDING_TARGETED_LIVE_BROWSER_VALIDATION",
        )
        self.assertEqual(manifest["predecessorManifest"],
                         "docs/acc01-iam-p01-h08-017-source-delta.json")
        self.assertEqual(manifest["predecessorManifestSha256"], H08_017_CANDIDATE)
        self.assertEqual(manifest["totalTaskPaths"], 245)
        self.assertNotIn("docs/acc01-iam-p01-h08-017-source-delta.json",
                         manifest["h08ChangedPaths"])
        preserved = {row["path"] for row in manifest["preservedFiles"]}
        self.assertIn("docs/source-snapshots/iam-p01-h08-018/scripts/"
                      "iam-p01-browser-validation.mjs", preserved)
        self.assertIn("docs/acc01-iam-p01-h08-017-source-delta.json", preserved)
        for name, digest in FROZEN_MIGRATIONS.items():
            path = ROOT / "deployments/local/acc01/migrations" / name
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), digest)
        self.assertIn(FAILED_H08_017_RUN, permission_successor.PRESERVED_RUNS)
        ownership = plan("a" * 64, "postgres@sha256:" + "b" * 64)
        ownership["runId"] = FAILED_H08_017_RUN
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
        with tempfile.TemporaryDirectory(
            prefix="h08 018 preserved ", dir=_approved_temp_root(),
        ) as directory:
            target = Path(directory) / FAILED_H08_017_RUN
            target.mkdir()
            manifest_hash = hashlib.sha256(CURRENT_MANIFEST.read_bytes()).hexdigest()
            (target / "ownership.json").write_text(json.dumps({
                "runId": FAILED_H08_017_RUN, "candidateSha256": manifest_hash,
                "revision": "acc01_008", "image": live_harness.PINNED_POSTGRESQL_IMAGE,
                "port": 32775, "database": "nexus_val_" + "1" * 32,
                "marker": "nexus-validation:" + FAILED_H08_017_RUN,
            }), encoding="utf-8")
            with self.assertRaises(ValueError) as raised:
                live_harness._ownership_for_owner(target)
            self.assertEqual(str(raised.exception), "harness-preserved-target-refused")


if __name__ == "__main__":
    unittest.main()

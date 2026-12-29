"""Owner-only backend/frontend readiness probe for targeted Browser validation.

Reads only the attested isolated runtime state and numeric-loopback endpoints.
Outputs bounded, sanitized JSON evidence; never includes response bodies,
headers, credentials, connection strings, raw exceptions or DOM text.
"""
import argparse
import hashlib
import http.client
import json
import os
import re
import sys
import time
from pathlib import Path

from iam_p01_isolated_runtime import _read_state, load_run

SCHEMA_VERSION = "iam-p01-browser-readiness-v1"
REVISION = "acc01_008"
MAX_BODY_BYTES = 2 * 1024 * 1024
ASSET_RE = re.compile(rb'(?:src|href)=["\'](/assets/[A-Za-z0-9_.-]+\.(?:js|css))["\']')
CONTENT_TYPES = {
    "text/html": "html",
    "application/xhtml+xml": "html",
    "application/json": "json",
    "text/javascript": "javascript",
    "application/javascript": "javascript",
    "application/ecmascript": "javascript",
    "text/ecmascript": "javascript",
    "text/css": "css",
    "text/plain": "text",
}


def classify_content_type(value):
    if not value:
        return "missing"
    normalized = str(value).split(";", 1)[0].strip().lower()
    if normalized in CONTENT_TYPES:
        return CONTENT_TYPES[normalized]
    if normalized.endswith("+json"):
        return "json"
    if normalized.startswith("font/") or "font-woff" in normalized:
        return "font"
    if normalized.startswith("image/"):
        return "image"
    return "other"


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def bounded_sha256_file(path):
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_BODY_BYTES:
        return None
    return sha256_bytes(path.read_bytes())


def request(port, path, timeout):
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
    try:
        connection.request(
            "GET", path,
            headers={"Host": f"127.0.0.1:{port}", "Connection": "close"},
        )
        response = connection.getresponse()
        body = response.read(MAX_BODY_BYTES + 1)
        return {
            "status": response.status,
            "contentType": response.getheader("Content-Type") or "",
            "body": body,
            "tooLarge": len(body) > MAX_BODY_BYTES,
        }
    except TimeoutError:
        return {"error": True, "timeout": True}
    except (OSError, http.client.HTTPException):
        return {"error": True, "timeout": False}
    finally:
        connection.close()


def normalize_path(value):
    try:
        return os.path.normcase(os.path.abspath(str(value)))
    except (TypeError, ValueError):
        return ""


def safe_name(value):
    try:
        name = Path(value).name
        return name if re.fullmatch(r"[A-Za-z0-9._ -]{1,120}", name) else "redacted"
    except (TypeError, ValueError):
        return "redacted"


def build_document(inputs):
    status = "passed" if inputs["passed"] else "failed"
    failure = inputs.get("failure") or {}
    return {
        "schemaVersion": SCHEMA_VERSION,
        "stage": "BrowserReadiness",
        "status": status,
        "runId": inputs.get("runId"),
        "candidateSha256": inputs.get("candidateSha256"),
        "installedRevision": REVISION,
        "targetAttestationBinding": inputs.get("attestationBinding"),
        "runtimeIdentity": inputs.get("runtimeIdentity"),
        "backendReadiness": inputs.get("backendReadiness"),
        "frontendReadiness": inputs.get("frontendReadiness"),
        "failureClassification": failure.get("classification"),
        "failedCheckId": failure.get("checkId"),
        "errorCategories": failure.get("errorCategories") or [],
        "elapsedMs": min(max(int(inputs.get("elapsedMs", 0)), 0), 999999),
        "timeoutCategory": failure.get("timeoutCategory") or "none",
        "redaction": {
            "credentialValuesIncluded": False,
            "rawHtmlExcluded": True,
            "rawHeadersExcluded": True,
            "rawConnectionStringExcluded": True,
            "rawExceptionExcluded": True,
            "bounded": True,
        },
        "productionAllowed": False,
        "engineeringAcceptanceGranted": False,
        "runtimeAcceptanceGranted": False,
    }


def probe(directory, console_directory, timeout):
    started = time.monotonic()
    run_dir, attestation_path, attestation, _credentials, attestation_sha = load_run(directory)
    ownership_path = run_dir / "ownership.json"
    ownership = json.loads(ownership_path.read_text("utf-8"))
    run_id = attestation["taskId"]
    candidate = attestation["candidateSha256"]
    if (ownership.get("runId") != run_id or ownership.get("candidateSha256") != candidate
            or ownership.get("revision") != REVISION
            or attestation.get("revision") != REVISION):
        return build_document({
            "passed": False, "runId": run_id, "candidateSha256": candidate,
            "attestationBinding": {
                "taskId": run_id, "clusterId": attestation.get("clusterId"),
                "database": attestation.get("database"), "marker": attestation.get("marker"),
                "revision": attestation.get("revision"),
                "attestationSha256": attestation_sha,
            },
            "failure": {
                "classification": "UNEXPECTED_FAILURE",
                "checkId": "readiness.ownership-binding",
                "errorCategories": ["ownership_binding_mismatch"],
            },
            "elapsedMs": int((time.monotonic() - started) * 1000),
        })
    state = _read_state(run_dir)
    binding = {
        "taskId": run_id, "clusterId": attestation.get("clusterId"),
        "database": attestation.get("database"), "marker": attestation.get("marker"),
        "revision": attestation.get("revision"),
        "attestationSha256": attestation_sha,
            "ownershipSha256": sha256_bytes(ownership_path.read_bytes()),
    }
    if (not isinstance(state, dict) or state.get("running") is not True
            or not isinstance(state.get("port"), int)
            or not (1024 <= state["port"] <= 65535)
            or state.get("taskId") != attestation.get("taskId")
            or state.get("database") != attestation.get("database")
            or state.get("marker") != attestation.get("marker")
            or state.get("revision") != attestation.get("revision")):
        return build_document({
            "passed": False, "runId": run_id, "candidateSha256": candidate,
            "attestationBinding": binding,
            "failure": {
                "classification": "FRONTEND_UNAVAILABLE",
                "checkId": "readiness.runtime-state",
                "errorCategories": ["runtime_state_mismatch"],
            },
            "elapsedMs": int((time.monotonic() - started) * 1000),
        })
    port = state["port"]
    origin = f"http://127.0.0.1:{port}"
    state_console = state.get("consoleDirectory")
    expected_console = normalize_path(console_directory)
    console_matches = bool(state_console) and normalize_path(state_console) == expected_console
    console_path = Path(console_directory)
    entry = {
        "passed": False, "runId": run_id, "candidateSha256": candidate,
        "attestationBinding": binding,
        "runtimeIdentity": {
            "pid": state.get("pid"), "port": port,
            "taskId": state.get("taskId"), "consoleDirectory": state_console,
            "consoleDirectoryName": safe_name(state_console or ""),
            "running": True, "loopbackOrigin": origin,
        },
    }

    def fail(classification, check_id, categories, timeout_category="none"):
        entry["failure"] = {
            "classification": classification, "checkId": check_id,
            "errorCategories": list(dict.fromkeys(categories)),
            "timeoutCategory": timeout_category,
        }
        entry["elapsedMs"] = int((time.monotonic() - started) * 1000)
        return build_document(entry)

    live = request(port, "/api/v1/health/live", timeout)
    ready = request(port, "/api/v1/health/ready", timeout)

    def backend_probe(result, expected):
        if result.get("error") or result.get("tooLarge"):
            return {"ok": False, "statusCode": None, "contentTypeClass": "missing",
                    "bodyStatus": None, "timeout": bool(result.get("timeout"))}
        ctype = classify_content_type(result["contentType"])
        body_status = None
        if ctype == "json" and len(result["body"]) <= 4096:
            try:
                parsed = json.loads(result["body"].decode("utf-8"))
                if isinstance(parsed, dict) and parsed.get("status") in {
                    "alive", "ready", "unavailable", "not_ready", "busy",
                }:
                    body_status = str(parsed.get("status"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                body_status = None
        return {"ok": result["status"] == 200 and ctype == "json"
                and body_status == expected,
                "statusCode": result["status"], "contentTypeClass": ctype,
                "bodyStatus": body_status, "timeout": False}

    live_result = backend_probe(live, "alive")
    ready_result = backend_probe(ready, "ready")
    entry["backendReadiness"] = {
        "passed": live_result["ok"] and ready_result["ok"],
        "live": live_result, "ready": ready_result,
    }
    if not entry["backendReadiness"]["passed"]:
        backend_timeout = bool(live_result.get("timeout") or ready_result.get("timeout"))
        return fail("BACKEND_UNAVAILABLE", "readiness.backend",
                    ["backend_unavailable"],
                    "http_timeout" if backend_timeout else "none")

    local_index = console_path / "index.html"
    local_index_sha = (
        bounded_sha256_file(local_index)
        if console_path.is_dir() and not console_path.is_symlink() else None
    )
    frontend = {
        "passed": False,
        "consoleDirectoryMatches": console_matches,
        "consoleDirectoryName": safe_name(state_console or ""),
        "localIndexSha256": local_index_sha,
        "servedIndexSha256": None,
        "indexMatches": False,
        "loginResponse": None,
        "assetCount": 0,
        "assetsExpected": 0,
        "assetsServed": 0,
        "failedAssetCount": 0,
        "assetIdentityVerified": False,
    }
    entry["frontendReadiness"] = frontend

    def fail_frontend(classification, check_id, categories, timeout_category="none"):
        entry["frontendReadiness"] = frontend
        entry["backendReadiness"] = {
            "passed": True, "live": live_result, "ready": ready_result,
        }
        return fail(classification, check_id, categories, timeout_category)

    if not console_matches or local_index_sha is None:
        return fail_frontend("FRONTEND_UNAVAILABLE", "frontend.serving-directory",
                             ["frontend_unavailable", "serving_directory_mismatch"])
    login = request(port, "/login", timeout)
    if login.get("error"):
        return fail_frontend("FRONTEND_UNAVAILABLE", "frontend.login-connection",
                             ["frontend_unavailable"],
                             "http_timeout" if login.get("timeout") else "none")
    if login.get("tooLarge"):
        return fail_frontend("FRONTEND_UNAVAILABLE", "frontend.login-response-limit",
                             ["frontend_unavailable"])
    ctype = classify_content_type(login["contentType"])
    frontend["loginResponse"] = {
        "statusCode": login["status"], "contentTypeClass": ctype,
        "htmlDocumentPresent": bool(
            login["body"].lstrip().startswith(b"<")
            and re.search(rb"<html(?:\s|>)", login["body"], re.IGNORECASE)
            and re.search(rb"<div\s+id=[\"']root[\"']", login["body"])
        ),
    }
    if login["status"] != 200:
        return fail_frontend("HTTP_RESPONSE_FAILED", "frontend.login-http",
                             ["http_4xx" if 400 <= login["status"] < 500
                              else "http_5xx" if login["status"] >= 500
                              else "http_status_error"])
    if ctype != "html":
        return fail_frontend("UNEXPECTED_CONTENT_TYPE", "frontend.login-content-type",
                             ["unexpected_content_type"])
    if not frontend["loginResponse"]["htmlDocumentPresent"]:
        return fail_frontend("FRONTEND_UNAVAILABLE", "frontend.login-document",
                             ["frontend_unavailable"])
    served_index_sha = sha256_bytes(login["body"])
    frontend["servedIndexSha256"] = served_index_sha
    frontend["indexMatches"] = served_index_sha == local_index_sha
    if not frontend["indexMatches"]:
        return fail_frontend("FRONTEND_UNAVAILABLE", "frontend.serving-mismatch",
                             ["frontend_unavailable", "serving_identity_mismatch"])
    assets = sorted(set(match.decode("ascii") for match in ASSET_RE.findall(login["body"])))
    assets = assets[:20]
    frontend["assetCount"] = len(assets)
    frontend["assetsExpected"] = len(assets)
    if not assets:
        return fail_frontend("FRONTEND_UNAVAILABLE", "frontend.assets-missing",
                             ["frontend_unavailable", "static_asset_failed"])
    served = 0
    failed = 0
    identity_ok = True
    for asset_path in assets:
        response = request(port, asset_path, timeout)
        suffix = Path(asset_path).suffix.lower()
        expected_class = "javascript" if suffix == ".js" else "css"
        if (response.get("error") or response.get("tooLarge")
                or response.get("status") != 200):
            failed += 1
            identity_ok = False
            continue
        actual_class = classify_content_type(response["contentType"])
        if actual_class != expected_class:
            failed += 1
        else:
            served += 1
        local_asset = console_path / asset_path.lstrip("/")
        local_sha = bounded_sha256_file(local_asset)
        if local_sha is None or sha256_bytes(response["body"]) != local_sha:
            failed += 1
            identity_ok = False
    frontend["assetsServed"] = served
    frontend["failedAssetCount"] = min(failed, 999)
    frontend["assetIdentityVerified"] = identity_ok and failed == 0 and served == len(assets)
    if failed or served != len(assets) or not frontend["assetIdentityVerified"]:
        return fail_frontend("STATIC_ASSET_LOADING_FAILED", "frontend.assets",
                             ["static_asset_failed"])
    frontend["passed"] = True
    entry["passed"] = True
    entry["elapsedMs"] = int((time.monotonic() - started) * 1000)
    return build_document(entry)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--owner-run", action="store_true", required=True)
    parser.add_argument("--directory", required=True)
    parser.add_argument("--console-directory", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--timeout", type=int, default=10)
    args = parser.parse_args()
    output = Path(args.output)
    if output.exists() or output.is_symlink() or not output.parent.is_dir():
        print("Browser readiness refused: fresh output path required.", file=sys.stderr)
        raise SystemExit(1)
    try:
        document = probe(Path(args.directory), Path(args.console_directory), args.timeout)
    except Exception:
        elapsed = 0
        document = build_document({
            "passed": False, "runId": None, "candidateSha256": None,
            "failure": {
                "classification": "UNEXPECTED_FAILURE",
                "checkId": "readiness.unexpected",
                "errorCategories": ["unexpected_failure"],
            },
            "elapsedMs": elapsed,
        })
    try:
        output.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")
    except OSError:
        print("Browser readiness evidence generation failed.", file=sys.stderr)
        raise SystemExit(1) from None
    if document["status"] != "passed":
        print(
            "Browser readiness diagnostic: "
            + json.dumps({
                "schemaVersion": SCHEMA_VERSION,
                "status": "failed",
                "failureClassification": document["failureClassification"],
                "failedCheckId": document["failedCheckId"],
                "errorCategories": document["errorCategories"],
            }, separators=(",", ":")),
            file=sys.stderr,
        )
        raise SystemExit(1)
    raise SystemExit(0)


if __name__ == "__main__":
    main()

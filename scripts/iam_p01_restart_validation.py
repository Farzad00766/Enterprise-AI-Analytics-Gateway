"""Owner-operated actual process restart and persisted-state validation."""
import argparse
import http.client
import json
import time
import urllib.parse
from pathlib import Path

from acc01_migrate import read_secret
from eaag_persistence.platform_history import verify_platform_history_with_executor
from iam_p01_isolated_runtime import (
    _http_ready, _read_state, load_run, start_runtime, stop_runtime,
)
from iam_p01_preparation import audit_reader


def _request(port, method, path, body=None, cookie=None, extra=None):
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    headers = {"Host": f"127.0.0.1:{port}", "Origin": f"http://127.0.0.1:{port}",
               "X-EAAG-CSRF": "1"}
    if cookie:
        headers["Cookie"] = cookie
    if body is not None:
        headers["Content-Type"] = "application/json"
    headers.update(extra or {})
    raw = json.dumps(body).encode() if body is not None else b""
    try:
        connection.request(method, path, body=raw, headers=headers)
        response = connection.getresponse()
        data = response.read()
        parsed = json.loads(data) if data else None
        return response.status, parsed, response.getheader("Set-Cookie")
    finally:
        connection.close()


def _require(value, message):
    if not value:
        raise SystemExit("Restart validation failed: " + message)


def _login(port, account, password):
    status, body, cookie = _request(port, "POST", "/api/v1/auth/login", {
        "principalId": account, "password": password,
    })
    _require(status == 200 and cookie and "eaag_controlled_session=" in cookie, "login")
    return cookie.split(";", 1)[0]


def _audit_chain(run_dir, attestation):
    with audit_reader(attestation, run_dir / "credentials") as connection:
        checkpoint = verify_platform_history_with_executor(connection.execute)
        return {"complete": checkpoint.complete, "eventCount": checkpoint.event_count,
                "lastSequence": checkpoint.last_sequence, "lastDigest": checkpoint.last_digest}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--owner-run", action="store_true", required=True)
    parser.add_argument("--directory", required=True)
    parser.add_argument("--timeout", type=int, default=25)
    args = parser.parse_args()
    run_dir, attestation_path, attestation, credentials, _ = load_run(args.directory)
    fixtures = json.loads((run_dir / "fixtures.json").read_text("utf-8"))
    actor = fixtures["actorId"]
    actor_password = read_secret(credentials / "fixture_actor")
    state = _read_state(run_dir)
    _require(state is not None and state.get("running") is True, "running process state")
    port = state["port"]
    _require(_http_ready(port), "pre-restart readiness")
    audit_before = _audit_chain(run_dir, attestation)
    actor_cookie = _login(port, actor, actor_password)
    nonce = format(time.time_ns(), "x")[-12:]
    target, create_op = "restartperson" + nonce, "oprestartcreate" + nonce
    target_password = "restart-validation-password-long-enough"
    status, _, _ = _request(port, "POST", "/api/v1/iam/operations", cookie=actor_cookie, body={
        "operationId": create_op, "action": "identity.create", "scope": {"type": "platform"},
        "principalId": target, "displayName": "Restart Persistence Person",
        "password": target_password, "preferences": {"locale": "en", "timezone": "UTC"},
    })
    _require(status == 201, "pre-restart identity create")
    update_op = "oprestartupdate" + nonce
    status, _, _ = _request(port, "POST", "/api/v1/iam/operations", cookie=actor_cookie, body={
        "operationId": update_op, "action": "identity.update", "scope": {"type": "platform"},
        "principalId": target, "expectedVersion": 1, "displayName": "Persisted After Restart",
    })
    _require(status == 201, "pre-restart update")
    target_cookie = _login(port, target, target_password)
    status, sessions, _ = _request(port, "GET", f"/api/v1/iam/users/{target}/sessions", cookie=actor_cookie)
    _require(status == 200 and sessions["items"], "session inventory")
    session_id = sessions["items"][0]["sessionId"]
    status, _, _ = _request(port, "POST", "/api/v1/iam/operations", cookie=actor_cookie, body={
        "operationId": "oprestartsession" + nonce, "action": "identity.sessions.revoke",
        "scope": {"type": "platform"}, "principalId": target, "expectedVersion": 1,
        "sessionId": session_id,
    })
    _require(status == 201, "pre-restart session revoke")
    status, _, _ = _request(port, "GET", "/api/v1/auth/me", cookie=target_cookie)
    _require(status == 401, "pre-restart revoked session denial")
    stopped = stop_runtime(run_dir, attestation_path, attestation, args.timeout)
    _require(stopped["status"] == "stopped", "process stop")
    restarted = start_runtime(
        run_dir, attestation_path, attestation, credentials, port,
        fixtures["operatorId"], fixtures["initialAdministratorId"],
        state.get("consoleDirectory"), args.timeout,
    )
    _require(restarted["pid"] != stopped["pid"], "new process identity")
    _require(_http_ready(port), "post-restart readiness")
    new_actor_cookie = _login(port, actor, actor_password)
    status, detail, _ = _request(port, "GET", f"/api/v1/iam/users/{target}", cookie=new_actor_cookie)
    _require(status == 200 and detail.get("displayName") == "Persisted After Restart"
             and detail.get("version") == 2, "persisted identity details")
    status, receipt, _ = _request(
        port, "GET", f"/api/v1/iam/operations/{create_op}?action=identity.create",
        cookie=new_actor_cookie,
    )
    _require(status == 200 and receipt.get("operationId") == create_op
             and receipt.get("principalId") == target and receipt.get("version") == 1,
             "durable receipt after restart")
    status, _, _ = _request(port, "GET", "/api/v1/auth/me", cookie=target_cookie)
    _require(status == 401, "revoked session denial after restart")
    audit_after = _audit_chain(run_dir, attestation)
    _require(audit_after["complete"] is True and audit_after["eventCount"] >= audit_before["eventCount"],
             "canonical Audit continuity")
    evidence = {
        "schemaVersion": "iam-p01-restart-validation-v1", "status": "passed",
        "taskId": attestation["taskId"], "clusterId": attestation["clusterId"],
        "previousPid": stopped["pid"], "newPid": restarted["pid"],
        "port": port, "persistedPrincipalId": target,
        "persistedVersion": 2, "receiptReconciled": True,
        "revokedSessionDeniedBeforeRestart": True,
        "revokedSessionDeniedAfterRestart": True,
        "canonicalAuditComplete": True,
        "auditEventCountBefore": audit_before["eventCount"],
        "auditEventCountAfter": audit_after["eventCount"],
        "productionAllowed": False,
    }
    (run_dir / "restart-validation.json").write_text(
        json.dumps(evidence, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(evidence, indent=2))


if __name__ == "__main__":
    main()

"""Actual owned HTTP, application restart and PostgreSQL restart validation.

No browser, reset, historical fixture or credential-bearing evidence. Cookie and
password material exists only in this process and the dedicated external vault.
"""

import hashlib
import http.client
import json
import socket
import subprocess
import sys
import time
from datetime import UTC, datetime, timedelta

from eaag_domain.errors import AuthorizationDenied
from eaag_domain.identity import AccountStatus, Principal
from eaag_domain.values import ConcurrencyVersion, PrincipalReference, PrincipalType, ResourceName
from eaag_identity_adapters.controlled import compose, operator_channel
from eaag_identity_adapters.security import OpaqueTokens
from eaag_persistence.fp004_configuration import acquire_store
from eaag_persistence.fp004_identity import reconstruct_platform
from fp004_postgresql import (
    ROOT,
    docker,
    load_state,
    private_directory,
    verify_baseline,
    verify_metadata,
)

RESULTS = []
REVOKED = {}


def check(name, condition):
    RESULTS.append({"scenario": name, "passed": bool(condition)})
    if not condition:
        raise RuntimeError("Scenario failed: " + name)


def request(port, path, method="GET", body=None, cookie=None, headers=None):
    values = {"Origin": f"http://127.0.0.1:{port}", "X-EAAG-CSRF": "1"}
    values.update(headers or {})
    if cookie is not None:
        values["Cookie"] = cookie
    raw = None
    if body is not None:
        raw = json.dumps(body).encode()
        values["Content-Type"] = "application/json"
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=8)
    try:
        connection.request(method, path, body=raw, headers=values)
        response = connection.getresponse()
        status, response_headers, payload = (
            response.status, dict(response.getheaders()), response.read(),
        )
        return status, {k.lower(): v for k, v in response_headers.items()}, payload
    finally:
        connection.close()


class OwnedProcess:
    def __init__(self, profile, port, account, directory=None):
        self.port = port
        with socket.socket() as test:
            test.bind(("127.0.0.1", port))
        arguments = [
            sys.executable, "-B", str(ROOT / "scripts/run_fp004_controlled_process.py"),
            "--profile", profile, "--port", str(port),
        ]
        if directory is not None:
            arguments += ["--credentials", str(directory / "runtime.json")]
        self.log = (ROOT / f".tools/fp004-validation/http-{profile}-{time.time_ns()}.txt").open(
            "w", encoding="utf-8"
        )
        self.process = subprocess.Popen(
            arguments, stdin=subprocess.PIPE, stdout=self.log, stderr=self.log, text=True,
        )
        initial = account if profile == "memory" else {"start": True}
        self.process.stdin.write(json.dumps(initial) + "\n")
        self.process.stdin.flush()
        for _ in range(50):
            if self.process.poll() is not None:
                raise RuntimeError("Owned controlled runtime exited during startup")
            try:
                if request(port, "/api/v1/health/ready")[0] == 200:
                    return
            except (OSError, http.client.HTTPException):
                pass
            time.sleep(0.1)
        self.stop()
        raise RuntimeError("Owned controlled runtime readiness deadline")

    def stop(self):
        if self.process.poll() is None:
            self.process.stdin.write("stop\n")
            self.process.stdin.flush()
            self.process.wait(timeout=20)
        self.log.close()
        check("owned process terminated " + str(self.process.pid), self.process.poll() == 0)


def http_contract(port, account, prefix):
    auth = "/api/v1/auth/"
    check(prefix + " unauthenticated me denied", request(port, auth + "me")[0] == 401)
    wrong = {**account, "password": OpaqueTokens().new().value}
    status, _, body = request(port, auth + "login", "POST", wrong)
    check(
        prefix + " invalid login sanitized",
        status == 401 and account["password"].encode() not in body,
    )
    for path in ("login", "logout"):
        status = request(
            port, auth + path, "POST", account if path == "login" else None,
            headers={"Origin": "http://127.0.0.1.evil", "X-EAAG-CSRF": "1"},
        )[0]
        check(prefix + " exact Origin " + path, status == 403)
        status = request(
            port, auth + path, "POST", account if path == "login" else None,
            headers={"X-EAAG-CSRF": ""},
        )[0]
        check(prefix + " CSRF " + path, status == 403)
    status, headers, body = request(port, auth + "login", "POST", account)
    check(prefix + " real login", status == 200)
    cookie = headers["set-cookie"]
    check(prefix + " cookie security", all(x in cookie for x in (
        "HttpOnly", "SameSite=Strict", "Path=/api/v1/auth", "Max-Age=3600",
    )) and "Domain=" not in cookie and b"token" not in body and b"password" not in body)
    old = cookie.split(";", 1)[0]
    REVOKED[prefix] = old
    check(prefix + " self and spoof denial",
          request(port, auth + "me", cookie=old)[0] == 200
          and request(port, auth + "me", cookie=old, headers={"X-Role": "admin"})[0] == 403)
    status, headers, _ = request(port, auth + "login", "POST", account, cookie=old)
    check(prefix + " fixation rotation", status == 200)
    current = headers["set-cookie"].split(";", 1)[0]
    check(prefix + " previous session revoked",
          current != old and request(port, auth + "me", cookie=old)[0] == 401)
    check(prefix + " body and method bounds",
          request(port, auth + "me", "POST")[0] == 405
          and request(port, auth + "login", "POST", {"x": "x" * 5000})[0] == 413)
    return current


def history(store):
    with store.begin() as tx:
        rows = tx.run("SELECT * FROM audit.fp004_platform_history()").mappings().all()
        return reconstruct_platform(rows)


def main():
    verify_baseline()
    state = load_state()
    directory = private_directory(state)
    memory_account = {
        "principalId": "synthetic-http-memory", "password": OpaqueTokens().new().value,
    }
    memory = OwnedProcess("memory", 8767, memory_account)
    try:
        cookie = http_contract(8767, memory_account, "memory")
        memory.process.stdin.write("expire-memory-session\n")
        memory.process.stdin.flush()
        for _ in range(20):
            expired = request(8767, "/api/v1/auth/me", cookie=cookie)[0] == 401
            if expired:
                break
            time.sleep(0.05)
        check("memory actual HTTP expiry via injected Clock", expired)
        check("memory actual logout",
              request(8767, "/api/v1/auth/logout", "POST", cookie=cookie)[0] == 200
              and request(8767, "/api/v1/auth/me", cookie=cookie)[0] == 401)
    finally:
        memory.stop()

    store = acquire_store(55484, directory / "runtime.json")
    service, _, _ = compose(store=store)
    account = {"principalId": OpaqueTokens().identifier(), "password": OpaqueTokens().new().value}
    from eaag_domain.identity import SecretText
    with operator_channel():
        service.create_local(Principal(
            PrincipalReference(account["principalId"], PrincipalType.HUMAN_USER),
            ResourceName("Synthetic Durable HTTP"), AccountStatus.ACTIVE, ConcurrencyVersion(1),
        ), SecretText(account["password"]))
    throttle = OpaqueTokens().identifier()
    with store.begin() as tx:
        check("persistent throttle admitted", tx.reserve(throttle, datetime.now(UTC), 3600, 1))
        tx.commit_isolated()
    app = OwnedProcess("postgresql", 8766, account, directory)
    try:
        cookie = http_contract(8766, account, "postgresql")
        # A distinct synthetic account avoids bypassing the bootstrap subject guard.
        lifecycle_id, lifecycle_password = OpaqueTokens().identifier(), OpaqueTokens().new()
        with operator_channel():
            service.create_local(Principal(
                PrincipalReference(lifecycle_id, PrincipalType.HUMAN_USER),
                ResourceName("Synthetic Expiry"), AccountStatus.ACTIVE, ConcurrencyVersion(1),
            ), lifecycle_password)

        class PastClock:
            def now(self):
                return datetime.now(UTC) - timedelta(hours=2)

        past_service, _, _ = compose(store=store, clock=PastClock())
        expired_session = past_service.login(lifecycle_id, lifecycle_password)
        check("postgresql actual HTTP expired session denied", request(
            8766, "/api/v1/auth/me",
            cookie="eaag_controlled_session=" + expired_session.token.value,
        )[0] == 401)
        disabled = service.login(lifecycle_id, lifecycle_password)
        with operator_channel():
            service.disable(lifecycle_id)
        check("postgresql actual HTTP disabled account denied", request(
            8766, "/api/v1/auth/me",
            cookie="eaag_controlled_session=" + disabled.token.value,
        )[0] == 401)
        records = history(store)
        retained = [(r.event.audit_event_id, r.integrity_digest) for r in records]
        first_pid = app.process.pid
        app.stop()
        app = OwnedProcess("postgresql", 8766, account, directory)
        check("application PID changed", app.process.pid != first_pid)
        check("session restored across application restart",
              request(8766, "/api/v1/auth/me", cookie=cookie)[0] == 200)
        check("revocation survives application restart",
              request(8766, "/api/v1/auth/me", cookie=REVOKED["postgresql"])[0] == 401)
        check("credentials authenticate after application restart",
              request(8766, "/api/v1/auth/login", "POST", account)[0] == 200)
        with store.begin() as tx:
            check("throttle survives application restart",
                  not tx.reserve(throttle, datetime.now(UTC), 3600, 1))
        verify_metadata(state)
        docker("stop", state["containerId"])
        check("database outage liveness preserved", request(8766, "/api/v1/health/live")[0] == 200)
        check("database outage readiness denied", request(8766, "/api/v1/health/ready")[0] == 503)
        check(
            "database outage no Memory fallback",
            request(8766, "/api/v1/auth/me", cookie=cookie)[0] == 503,
        )
        app.stop()
        docker("restart", state["containerId"])
        verify_metadata(state)
        for _ in range(60):
            ready = subprocess.run(
                ["docker", "exec", state["containerId"], "pg_isready",
                 "-U", "fp004_provisioner", "-d", state["database"]],
                capture_output=True,
            )
            if ready.returncode == 0:
                break
            time.sleep(0.5)
        else:
            raise RuntimeError("Owned PostgreSQL restart deadline")
        # Verify exact original container, volume, cluster and revision.
        from fp004_postgresql import check_admin, engine_for
        admin = engine_for(state)
        try:
            with admin.connect() as connection:
                check_admin(connection, state)
        finally:
            admin.dispose()
        app = OwnedProcess("postgresql", 8766, account, directory)
        check("session restored across PostgreSQL restart",
              request(8766, "/api/v1/auth/me", cookie=cookie)[0] == 200)
        check("revocation survives PostgreSQL restart",
              request(8766, "/api/v1/auth/me", cookie=REVOKED["postgresql"])[0] == 401)
        status, headers, _ = request(8766, "/api/v1/auth/login", "POST", account)
        check("identity and credentials survive PostgreSQL restart", status == 200)
        new_cookie = headers["set-cookie"].split(";", 1)[0]
        # Dispose parent pool's pre-outage connections before reconnecting.
        store.engine.dispose()
        store.verify()
        after = history(store)
        retained_after = [
            (r.event.audit_event_id, r.integrity_digest) for r in after[:len(retained)]
        ]
        check(
            "canonical Audit survives both restarts",
            retained_after == retained,
        )
        with store.begin() as tx:
            check("throttle survives PostgreSQL restart",
                  not tx.reserve(throttle, datetime.now(UTC), 3600, 1))
            credential = tx.credential(account["principalId"])
            check("no plaintext credential storage",
                  credential.verifier.value != account["password"]
                  and credential.verifier.value.startswith("$argon2id$"))
        with operator_channel():
            try:
                service.arm("bootstrap")
            except AuthorizationDenied:
                check("bootstrap remains closed after restarts", True)
            else:
                check("bootstrap remains closed after restarts", False)
        status, deletion, _ = request(
            8766, "/api/v1/auth/logout", "POST", cookie=new_cookie,
        )
        check("actual persistent logout and cookie deletion",
              status == 200 and "Max-Age=0" in deletion["set-cookie"]
              and request(8766, "/api/v1/auth/me", cookie=new_cookie)[0] == 401)
        RESULTS.append({
            "scenario": "durable Audit prefix binding", "passed": True,
            "records": len(retained),
            "sha256": hashlib.sha256(json.dumps(retained).encode()).hexdigest(),
        })
    finally:
        if app.process.poll() is None:
            app.stop()
        service.close()
    return state


if __name__ == "__main__":
    result = {"scope": "actual task-owned Memory/PostgreSQL HTTP and restart, not browser"}
    try:
        state = main()
        result.update(
            passed=True, exitCode=0, containerId=state["containerId"], clusterId=state["clusterId"],
            volume=state["volumeName"], database=state["database"], migration=state["migration"],
        )
    except Exception as error:
        result.update(passed=False, exitCode=1, errorType=type(error).__name__)
        if type(error) is RuntimeError:
            result["failedScenario"] = str(error)
    result["checks"] = RESULTS
    output = ROOT / ".tools/fp004-validation" / ("http-durability-" + str(time.time_ns()) + ".json")
    output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result))
    raise SystemExit(result["exitCode"])

"""Owner-operated durable HTTP probe for IAM P01; no secrets in argv/evidence."""
import argparse
import getpass
import http.client
import json
import sys
import time
import urllib.parse
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--owner-run", action="store_true", required=True)
    parser.add_argument("--base-url", default="http://127.0.0.1:8765")
    parser.add_argument("--account", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--organization-id")
    parser.add_argument("--admitted-subject")
    args = parser.parse_args()
    parsed = urllib.parse.urlparse(args.base_url)
    if parsed.scheme != "http" or parsed.hostname != "127.0.0.1" or not parsed.port:
        raise SystemExit("Numeric loopback HTTP URL required")
    password = (getpass.getpass("P01 probe account password: ")
                if sys.stdin.isatty() else sys.stdin.readline().rstrip("\r\n"))
    if not password:
        raise SystemExit("Explicit Owner password required")
    output = Path(args.output)
    if output.exists() or output.is_symlink() or not output.parent.is_dir():
        raise SystemExit("Fresh external evidence output required")
    nonce = format(time.time_ns(), "x")[-12:]
    person = "httpprobe" + nonce
    op_prefix = "ophttpprobe" + nonce
    connection = http.client.HTTPConnection(parsed.hostname, parsed.port, timeout=10)
    cookie = None

    def request(method, path, body=None, headers=None):
        values = {"Host": f"127.0.0.1:{parsed.port}", "Origin": args.base_url,
                  "X-EAAG-CSRF": "1"}
        if cookie:
            values["Cookie"] = cookie
        if body is not None:
            values["Content-Type"] = "application/json"
        values.update(headers or {})
        raw = json.dumps(body).encode() if body is not None else b""
        connection.request(method, path, body=raw, headers=values)
        response = connection.getresponse()
        data = response.read()
        parsed_body = json.loads(data) if data else None
        set_cookie = response.getheader("Set-Cookie")
        return response.status, parsed_body, set_cookie

    try:
        status, body, set_cookie = request("POST", "/api/v1/auth/login", {
            "principalId": args.account, "password": password,
        })
        if status != 200 or not set_cookie or "eaag_controlled_session=" not in set_cookie:
            raise SystemExit("Probe login failed")
        cookie = set_cookie.split(";", 1)[0]
        checks = []
        status, page, _ = request("GET", "/api/v1/iam/users?limit=25")
        if status != 200 or page.get("scope", {}).get("type") != "platform" or not isinstance(page.get("items"), list):
            raise SystemExit("Directory contract failed")
        checks.append("platform-directory")
        status, created, _ = request("POST", "/api/v1/iam/operations", {
            "operationId": op_prefix + "create", "action": "identity.create",
            "scope": {"type": "platform"}, "principalId": person,
            "displayName": "HTTP Probe Person", "password": "validation-password-long-enough",
            "preferences": {"locale": "en", "timezone": "UTC"},
        })
        if status != 201 or created.get("outcome") != "committed" or created.get("version") != 1:
            raise SystemExit("Durable create receipt failed")
        checks.append("create-user-receipt")
        status, detail, _ = request("GET", "/api/v1/iam/users/" + person)
        if status != 200 or detail.get("identityStatus") != "active" or detail.get("version") != 1:
            raise SystemExit("Durable detail failed")
        status, _, _ = request("GET", "/api/v1/iam/operations/" + op_prefix + "create?action=identity.create")
        if status != 200:
            raise SystemExit("Durable receipt reconciliation failed")
        checks.append("receipt-reconciliation")
        status, sessions, _ = request("GET", "/api/v1/iam/users/" + args.account + "/sessions")
        if status != 200 or not isinstance(sessions.get("items"), list):
            raise SystemExit("Durable session inventory failed")
        checks.append("session-inventory")
        status, updated, _ = request("POST", "/api/v1/iam/operations", {
            "operationId": op_prefix + "update", "action": "identity.update",
            "scope": {"type": "platform"}, "principalId": person, "expectedVersion": 1,
            "displayName": "HTTP Probe Updated",
            "preferences": {"locale": "fa", "timezone": "Asia/Tehran"},
        })
        if status != 201 or updated.get("version") != 2:
            raise SystemExit("Durable profile update failed")
        checks.append("profile-revision")
        status, suspended, _ = request("POST", "/api/v1/iam/operations", {
            "operationId": op_prefix + "suspend", "action": "identity.suspend",
            "scope": {"type": "platform"}, "principalId": person, "expectedVersion": 2,
        })
        if status != 201 or suspended.get("version") != 3:
            raise SystemExit("Durable suspend failed")
        status, activated, _ = request("POST", "/api/v1/iam/operations", {
            "operationId": op_prefix + "reactivate", "action": "identity.reactivate",
            "scope": {"type": "platform"}, "principalId": person, "expectedVersion": 3,
        })
        if status != 201 or activated.get("version") != 4:
            raise SystemExit("Durable reactivate failed")
        checks.append("identity-lifecycle")
        status, _, _ = request("GET", "/api/v1/iam/users?organizationId=foreign-org")
        if status != 404:
            raise SystemExit("Cross-tenant directory denial failed")
        status, _, _ = request("GET", "/api/v1/iam/users", headers={"X-Principal-Id": args.account})
        if status != 403:
            raise SystemExit("Asserted identity header denial failed")
        checks.append("directory-denial")
        if args.organization_id and args.admitted_subject:
            status, added, _ = request("POST", "/api/v1/iam/operations", {
                "operationId": op_prefix + "memberadd", "action": "membership.add",
                "scope": {"type": "organization", "organizationId": args.organization_id},
                "principalId": args.admitted_subject,
            })
            if status != 201 or added.get("version") != 1:
                raise SystemExit("Durable organization membership add failed")
            status, scopes, _ = request("GET", "/api/v1/iam/users/" + args.admitted_subject
                                        + "/membership-scopes?organizationId=" + args.organization_id)
            if status != 200 or not isinstance(scopes.get("items"), list):
                raise SystemExit("Durable membership selector failed")
            checks.append("membership-selector")
        with output.open("x", encoding="utf-8") as stream:
            json.dump({
                "schemaVersion": "iam-p01-durable-http-v1", "status": "passed",
                "checks": checks, "createdPrincipalId": person,
                "productionAllowed": False, "acceptanceGranted": False,
            }, stream, indent=2)
            stream.write("\n")
    finally:
        password = ""
        connection.close()


if __name__ == "__main__":
    main()

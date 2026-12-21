"""Actual controlled ASGI/service/policy/canonical Memory composition; no database mock."""

import json
import unittest
from copy import deepcopy
from unittest.mock import patch

from eaag_control_plane.organization_runtime import create_organization_app
from eaag_control_plane.runtime import ExecutionMode, RuntimeConfig
from eaag_domain.identity import AccountStatus, Principal
from eaag_domain.organizations import MembershipStatus, OrganizationMembership
from eaag_domain.values import (
    ConcurrencyVersion, OrganizationId, PrincipalReference, PrincipalType, ResourceName,
)
from eaag_identity_adapters.controlled import operator_channel
from eaag_identity_adapters.security import OpaqueTokens


class ManagementHTTP(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.app = create_organization_app(RuntimeConfig(ExecutionMode.CONTROLLED_DEVELOPMENT))
        self.lifecycle = self.app.runtime.lifespan()
        await self.lifecycle.__aenter__()
        self.password = OpaqueTokens().new()
        self.principal = PrincipalReference("synthetic-http", PrincipalType.HUMAN_USER)
        with operator_channel():
            proof = self.app.service.arm("bootstrap")
            self.app.service.bootstrap(
                proof, self.principal.principal_id, ResourceName("Synthetic HTTP"), self.password,
            )
            self.app.management_store.approve_initial_administrator(self.principal)

    async def asyncTearDown(self):
        await self.lifecycle.__aexit__(None, None, None)

    async def request(self, path, method="GET", body=None, cookie=None, headers=None, raw=None):
        sent = []
        values = {
            b"host": b"127.0.0.1:8765", b"origin": b"http://127.0.0.1:5173",
            b"x-eaag-csrf": b"1",
        }
        data = b""
        if body is not None:
            data = json.dumps(body).encode()
            values[b"content-type"] = b"application/json"
        if cookie is not None:
            values[b"cookie"] = cookie
        values.update(headers or {})
        messages = [{"type": "http.request", "body": data, "more_body": False}]

        async def receive():
            return messages.pop(0) if messages else {"type": "http.disconnect"}

        async def send(value):
            sent.append(value)

        await self.app({
            "type": "http", "path": path, "raw_path": raw or path.encode(),
            "query_string": b"", "method": method, "headers": list(values.items()),
            "client": ("127.0.0.1", 3456), "server": ("127.0.0.1", 8765),
            "scheme": "http", "http_version": "1.1",
        }, receive, send)
        return sent[0]["status"], sent[0]["headers"], json.loads(sent[1]["body"])

    async def login(self, principal_id=None):
        status, headers, _ = await self.request("/api/v1/auth/login", "POST", {
            "principalId": principal_id or self.principal.principal_id, "password": self.password.value,
        })
        self.assertEqual(status, 200)
        cookies = [value for key, value in headers if key == b"set-cookie"]
        self.assertTrue(any(b"Path=/api/v1; Max-Age=3600" in c for c in cookies))
        self.assertTrue(any(b"Path=/api/v1/auth; Max-Age=0" in c for c in cookies))
        return cookies[0].split(b";", 1)[0]

    async def test_r02_reference_requires_session_and_rejects_identity_headers(self):
        path = "/api/v1/reference-data/timezones"
        self.assertEqual((await self.request(path))[0], 401)
        cookie = await self.login()
        self.assertEqual((await self.request(
            path, cookie=cookie, headers={b"x-principal-id": b"synthetic-http"},
        ))[0], 403)
        status, _, catalogue = await self.request(path, cookie=cookie)
        self.assertEqual(status, 200)
        self.assertEqual(catalogue["dataset"], "timezones")
        self.assertEqual(catalogue["version"], "iana-zone1970-2025b+UTC-v1")
        self.assertIn({"id": "UTC", "offsetSeconds": 0}, catalogue["items"])

    async def test_r02_discovery_is_org_scoped_and_not_approval(self):
        cookie = await self.login()
        status, _, created = await self.request("/api/v1/organizations", "POST", {
            "name": "R02 organization", "administratorId": self.principal.principal_id,
        }, cookie)
        self.assertEqual(status, 201)
        self.assertEqual(set(created), {"organization", "defaultWorkspace"})
        self.assertEqual(set(created["organization"]), {"organizationId", "name"})
        self.assertEqual(set(created["defaultWorkspace"]), {"organizationId", "workspaceId"})
        self.assertEqual(len(self.app.management_store.state.organizations), 1)
        org_id = created["organization"]["organizationId"]
        path = "/api/v1/organizations/" + org_id + "/principals"
        self.assertEqual((await self.request(path))[0], 401)
        status, _, page = await self.request(path, cookie=cookie)
        self.assertEqual(status, 200)
        self.assertEqual(page["organizationId"], org_id)
        self.assertEqual(page["items"], [{
            "principalId": self.principal.principal_id, "displayName": "Synthetic HTTP",
        }])
        self.assertEqual(set(page["items"][0]), {"principalId", "displayName"})
        # This literal is a missing reference, not an existing foreign tenant.
        self.assertNotIn(OrganizationId("other-org"), self.app.management_store.state.organizations)
        denied = await self.request("/api/v1/organizations/other-org/principals", cookie=cookie)
        self.assertEqual(denied[0], 404)
        self.assertEqual(denied[2]["error"]["code"], "not_found")
        self.assertNotIn("items", denied[2])
        self.assertEqual((await self.request(
            path, cookie=cookie, headers={b"x-organization-id": b"other-org"},
        ))[0], 403)

    async def test_r02_existing_foreign_org_is_concealed_after_authorized_discovery(self):
        cookie = await self.login()
        status, _, own = await self.request("/api/v1/organizations", "POST", {
            "name": "R02 own organization", "administratorId": self.principal.principal_id,
        }, cookie)
        self.assertEqual(status, 201)
        own_id = own["organization"]["organizationId"]
        other = PrincipalReference("r02-other-admin", PrincipalType.HUMAN_USER)
        # Established local synthetic-principal + explicit operator approval
        # pattern. The platform creator is NOT the other initial administrator.
        with operator_channel():
            self.app.service.create_local(Principal(
                other, ResourceName("R02 Other Administrator"),
                AccountStatus.ACTIVE, ConcurrencyVersion(1),
            ), self.password)
            self.app.management_store.approve_initial_administrator(other)
        self.assertIs(self.app.management_store.identity_service, self.app.service)
        with self.app.service.store.begin() as identity_tx:
            for principal in (self.principal, other):
                account = identity_tx.principal(principal.principal_id)
                self.assertEqual(account.reference, principal)
                self.assertEqual(account.status, AccountStatus.ACTIVE)
                self.assertEqual(account.reference.principal_type, PrincipalType.HUMAN_USER)
        before = len(self.app.management_store.state.organizations)
        # A committed create must not invoke an independently authorized read.
        with patch.object(self.app.management, "workspace_view", side_effect=AssertionError("post-commit read")):
            status, _, foreign = await self.request("/api/v1/organizations", "POST", {
                "name": "R02 existing foreign organization", "administratorId": other.principal_id,
            }, cookie)
        self.assertEqual(status, 201)
        foreign_id = foreign["organization"]["organizationId"]
        foreign_ws_id = foreign["defaultWorkspace"]["workspaceId"]
        self.assertEqual(foreign, {
            "organization": {"organizationId": foreign_id, "name": "R02 existing foreign organization"},
            "defaultWorkspace": {"organizationId": foreign_id, "workspaceId": foreign_ws_id},
        })
        self.assertEqual(len(self.app.management_store.state.organizations), before + 1)
        self.assertEqual(len(self.app.management_store.state.organizations), 2)
        self.assertNotEqual(own_id, foreign_id)
        self.assertIn(OrganizationId(foreign_id), self.app.management_store.state.organizations)
        self.assertNotIn(
            (OrganizationId(foreign_id), self.principal.principal_id),
            self.app.management_store.state.organization_members,
        )
        self.assertNotIn(
            (foreign_ws_id, self.principal.principal_id),
            {(key[0].value, key[1]) for key in self.app.management_store.state.workspace_members},
        )
        self.assertFalse(any(
            item.principal == self.principal and item.scope.organization_id == OrganizationId(foreign_id)
            for item in self.app.management_store.state.assignments
        ))
        events = [entry.record.event for entry in self.app.service.store.audit.pending(100)]
        for action in ("organization.create", "workspace.create", "organization.initial-administration"):
            self.assertEqual(len([event for event in events if event.action == action and event.outcome.value == "succeeded"]), 2)
        creation_events = [event for event in events if event.action == "organization.create"]
        self.assertEqual(len({event.request_id for event in creation_events}), 2)
        for event in creation_events:
            cohort = [item for item in events if item.request_id == event.request_id]
            self.assertEqual({item.action for item in cohort}, {
                "organization.create", "workspace.create", "organization.initial-administration",
            })
        other_cookie = await self.login(other.principal_id)
        status, _, readable = await self.request(
            "/api/v1/organizations/" + foreign_id, cookie=other_cookie,
        )
        self.assertEqual((status, readable["organizationId"]), (200, foreign_id))
        self.assertEqual((await self.request("/api/v1/workspaces/" + foreign_ws_id, cookie=other_cookie))[0], 200)
        foreign_path = "/api/v1/organizations/" + foreign_id + "/principals"
        status, _, other_page = await self.request(foreign_path, cookie=other_cookie)
        self.assertEqual(status, 200)
        self.assertEqual(other_page["items"], [{
            "principalId": other.principal_id, "displayName": "R02 Other Administrator",
        }])
        own_path = "/api/v1/organizations/" + own_id + "/principals"
        status, _, own_page = await self.request(own_path, cookie=cookie)
        self.assertEqual((status, own_page["organizationId"]), (200, own_id))
        self.assertEqual(own_page["items"], [{
            "principalId": self.principal.principal_id, "displayName": "Synthetic HTTP",
        }])
        # Same authenticated caller: a permit for own_id must never authorize
        # foreign_id. A verified existing foreign tenant is concealed exactly
        # like a missing reference, not accepted as either 403 or 404.
        missing_path = "/api/v1/organizations/other-org/principals"
        self.assertNotIn(OrganizationId("other-org"), self.app.management_store.state.organizations)
        concealed = await self.request(foreign_path, cookie=cookie)
        missing = await self.request(missing_path, cookie=cookie)
        self.assertEqual(missing[0], 404)
        self.assertEqual(concealed[0], 404)
        self.assertEqual(missing[2]["error"]["code"], "not_found")
        self.assertEqual(concealed[2]["error"]["code"], "not_found")
        self.assertNotIn("items", concealed[2])
        self.assertNotIn("total", concealed[2])
        self.assertEqual(concealed[2], missing[2])
        for resource_path in ("/api/v1/organizations/" + foreign_id, "/api/v1/workspaces/" + foreign_ws_id):
            status, _, denied = await self.request(resource_path, cookie=cookie)
            self.assertEqual(status, 404)
            self.assertEqual(denied["error"]["code"], "not_found")
        status, _, again = await self.request(own_path, cookie=cookie)
        self.assertEqual((status, again["organizationId"], again["items"]), (200, own_id, own_page["items"]))

    async def test_r02_discovered_member_still_requires_operator_approval(self):
        cookie = await self.login()
        status, _, created = await self.request("/api/v1/organizations", "POST", {
            "name": "R02 approval boundary", "administratorId": self.principal.principal_id,
        }, cookie)
        self.assertEqual(status, 201)
        org_id = created["organization"]["organizationId"]
        member = PrincipalReference("r02-unapproved-member", PrincipalType.HUMAN_USER)
        with operator_channel():
            self.app.service.create_local(Principal(
                member, ResourceName("R02 Unapproved Member"),
                AccountStatus.ACTIVE, ConcurrencyVersion(1),
            ), self.password)
        # Synthetic membership fact only; no operator approval or role grant.
        self.app.management_store.state.organization_members[
            (OrganizationId(org_id), member.principal_id)
        ] = OrganizationMembership(
            OrganizationId(org_id), member.principal_id,
            MembershipStatus.ACTIVE, ConcurrencyVersion(1),
        )
        self.assertNotIn(member, self.app.management_store.approved_administrators)
        before = deepcopy(self.app.management_store.state)
        approvals = set(self.app.management_store.approved_administrators)
        path = "/api/v1/organizations/" + org_id
        status, _, page = await self.request(path + "/principals", cookie=cookie)
        self.assertEqual(status, 200)
        self.assertIn({
            "principalId": member.principal_id, "displayName": "R02 Unapproved Member",
        }, page["items"])
        for item in page["items"]:
            self.assertEqual(set(item), {"principalId", "displayName"})
        self.assertEqual(self.app.management_store.state, before)
        self.assertEqual(self.app.management_store.approved_administrators, approvals)
        status, _, denied = await self.request(path + "/workspaces", "POST", {
            "name": "R02 must not provision unapproved member",
            "administratorId": member.principal_id,
        }, cookie)
        self.assertEqual(status, 404)
        self.assertEqual(denied["error"]["code"], "not_found")
        self.assertEqual(self.app.management_store.state, before)
        self.assertEqual(self.app.management_store.approved_administrators, approvals)

    async def test_r02_discovery_does_not_cache_workspace_creation_authority(self):
        cookie = await self.login()
        status, _, created = await self.request("/api/v1/organizations", "POST", {
            "name": "R02 creation authority", "administratorId": self.principal.principal_id,
        }, cookie)
        self.assertEqual(status, 201)
        org_id = created["organization"]["organizationId"]
        path = "/api/v1/organizations/" + org_id
        status, _, page = await self.request(path + "/principals", cookie=cookie)
        self.assertEqual(status, 200)
        self.assertEqual(page["organizationId"], org_id)
        state = self.app.management_store.state
        scoped = [
            item for item in state.assignments
            if item.principal == self.principal and item.scope.kind == "organization"
            and item.scope.organization_id == OrganizationId(org_id)
        ]
        self.assertTrue(scoped)
        # A real, versioned domain revocation of test fixture assignments.
        # No mock evaluator, cached permit or production override is introduced.
        state.assignments = [
            item.revoke(item.version) if item in scoped else item
            for item in state.assignments
        ]
        self.assertEqual(
            state.organization_members[(OrganizationId(org_id), self.principal.principal_id)].status,
            MembershipStatus.ACTIVE,
        )
        self.assertIn(self.principal, self.app.management_store.approved_administrators)
        before = deepcopy(state)
        status, _, denied = await self.request(path + "/workspaces", "POST", {
            "name": "R02 must reauthorize creation",
            "administratorId": self.principal.principal_id,
        }, cookie)
        self.assertEqual(status, 404)
        self.assertEqual(denied["error"]["code"], "not_found")
        status, _, denied = await self.request(path + "/principals", cookie=cookie)
        self.assertEqual(status, 404)
        self.assertEqual(denied["error"]["code"], "not_found")
        self.assertNotIn("items", denied)
        self.assertEqual(self.app.management_store.state, before)

    async def test_r03_rejected_organization_administrator_leaves_no_partial_provisioning(self):
        cookie = await self.login()
        unapproved = PrincipalReference("r03-unapproved-admin", PrincipalType.HUMAN_USER)
        with operator_channel():
            self.app.service.create_local(Principal(
                unapproved, ResourceName("Unapproved"), AccountStatus.ACTIVE, ConcurrencyVersion(1),
            ), self.password)
        self.assertNotIn(unapproved, self.app.management_store.approved_administrators)
        before = deepcopy(self.app.management_store.state)
        for administrator in ("r03-missing-admin", unapproved.principal_id):
            with self.subTest(administrator=administrator):
                status, _, error = await self.request("/api/v1/organizations", "POST", {
                    "name": "Must not commit", "administratorId": administrator,
                }, cookie)
                self.assertEqual(status, 404)
                self.assertEqual(error["error"]["code"], "not_found")
                self.assertEqual(self.app.management_store.state, before)

    async def test_r03_workspace_create_already_separates_distinct_admin_result_from_read(self):
        cookie = await self.login()
        status, _, receipt = await self.request("/api/v1/organizations", "POST", {
            "name": "Workspace response review", "administratorId": self.principal.principal_id,
        }, cookie)
        self.assertEqual(status, 201)
        org_id = OrganizationId(receipt["organization"]["organizationId"])
        other = PrincipalReference("r03-workspace-admin", PrincipalType.HUMAN_USER)
        with operator_channel():
            self.app.service.create_local(Principal(
                other, ResourceName("Workspace administrator"), AccountStatus.ACTIVE, ConcurrencyVersion(1),
            ), self.password)
            self.app.management_store.approve_initial_administrator(other)
        self.app.management_store.state.organization_members[(org_id, other.principal_id)] = OrganizationMembership(
            org_id, other.principal_id, MembershipStatus.ACTIVE, ConcurrencyVersion(1),
        )
        before = len(self.app.management_store.state.workspaces)
        with patch.object(self.app.management, "workspace_view", side_effect=AssertionError("post-commit read")):
            status, _, created = await self.request(
                "/api/v1/organizations/" + org_id.value + "/workspaces", "POST",
                {"name": "Distinct workspace administrator", "administratorId": other.principal_id}, cookie,
            )
        self.assertEqual(status, 201)
        self.assertEqual(len(self.app.management_store.state.workspaces), before + 1)
        path = "/api/v1/workspaces/" + created["workspaceId"]
        status, _, denied = await self.request(path, cookie=cookie)
        self.assertEqual(status, 404)
        self.assertEqual(denied["error"]["code"], "not_found")
        other_cookie = await self.login(other.principal_id)
        self.assertEqual((await self.request(path, cookie=other_cookie))[0], 200)

    async def test_real_login_create_default_discovery_context_and_rename(self):
        cookie = await self.login()
        status, _, created = await self.request("/api/v1/organizations", "POST", {
            "name": "Synthetic Org", "administratorId": self.principal.principal_id,
        }, cookie)
        self.assertEqual(status, 201)
        org = created["organization"]
        default = created["defaultWorkspace"]
        path = "/api/v1/organizations/" + org["organizationId"]
        status, _, org = await self.request(path, cookie=cookie)
        self.assertEqual(status, 200)
        status, _, page = await self.request("/api/v1/organizations", cookie=cookie)
        self.assertEqual((status, page["total"]), (200, 1))
        self.assertEqual((await self.request("/api/v1/contexts", cookie=cookie))[0], 200)
        status, _, updated = await self.request(path, "PATCH", {
            "name": "Renamed Org", "version": org["version"],
        }, cookie)
        self.assertEqual((status, updated["name"]), (200, "Renamed Org"))
        status, _, _ = await self.request(path, "PATCH", {
            "name": "Stale", "version": org["version"],
        }, cookie)
        self.assertEqual(status, 409)
        ws_path = "/api/v1/workspaces/" + default["workspaceId"]
        self.assertEqual((await self.request(ws_path, cookie=cookie))[0], 200)

    async def test_settings_update_validates_shape_revision_and_immutable_owner(self):
        cookie = await self.login()
        status, _, created = await self.request("/api/v1/organizations", "POST", {
            "name": "Settings Org", "administratorId": self.principal.principal_id,
        }, cookie)
        self.assertEqual(status, 201)
        org = created["organization"]
        default = created["defaultWorkspace"]
        path = "/api/v1/organizations/" + org["organizationId"]
        status, _, org = await self.request(path, cookie=cookie)
        self.assertEqual(status, 200)
        status, _, default = await self.request("/api/v1/workspaces/" + default["workspaceId"], cookie=cookie)
        self.assertEqual(status, 200)
        self.assertEqual(org["settings"]["locale"], "en")
        status, _, updated = await self.request(path, "PATCH", {
            "version": org["version"],
            "settings": {
                "businessTimezone": "Asia/Tehran", "locale": "fa",
                "retentionPolicyRef": "retention-1", "localityPolicyRef": None,
            },
        }, cookie)
        self.assertEqual((status, updated["settings"]["locale"]), (200, "fa"))
        self.assertEqual(updated["organizationId"], org["organizationId"])
        self.assertEqual((await self.request(path, "PATCH", {
            "version": org["version"],
            "settings": {
                "businessTimezone": "UTC", "locale": "en",
                "retentionPolicyRef": None, "localityPolicyRef": None,
            },
        }, cookie))[0], 409)
        ws_path = "/api/v1/workspaces/" + default["workspaceId"]
        status, _, changed = await self.request(ws_path, "PATCH", {
            "version": default["version"],
            "settings": {
                "businessTimezone": "UTC",
                "policyRefs": [{"resourceId": "resource-1", "revision": "revision-1"}],
            },
        }, cookie)
        self.assertEqual((status, changed["workspaceId"]), (200, default["workspaceId"]))

    async def test_security_guards_and_no_mass_assignment_or_physical_delete(self):
        cookie = await self.login()
        for headers in (
            {b"host": b"localhost:8765"}, {b"x-role": b"administrator"},
            {b"x-organization-id": b"foreign"}, {b"x-forwarded-host": b"127.0.0.1:8765"},
        ):
            self.assertEqual((await self.request(
                "/api/v1/organizations", cookie=cookie, headers=headers,
            ))[0], 403)
        self.assertEqual((await self.request("/api/v1/organizations"))[0], 401)
        self.assertEqual((await self.request(
            "/api/v1/organizations", "POST", {}, cookie, {b"x-eaag-csrf": b""},
        ))[0], 403)
        self.assertEqual((await self.request(
            "/api/v1/organizations", "POST",
            {"name": "X", "administratorId": self.principal.principal_id, "role": "admin"}, cookie,
        ))[0], 400)
        self.assertEqual((await self.request(
            "/api/v1/organizations", "DELETE", cookie=cookie,
        ))[0], 405)

    async def test_logout_deletes_both_paths_and_protected_access_denies(self):
        cookie = await self.login()
        status, headers, _ = await self.request("/api/v1/auth/logout", "POST", cookie=cookie)
        self.assertEqual(status, 200)
        cookies = [value for key, value in headers if key == b"set-cookie"]
        self.assertEqual(len(cookies), 2)
        self.assertTrue(all(b"Max-Age=0" in c for c in cookies))
        self.assertEqual((await self.request("/api/v1/contexts", cookie=cookie))[0], 401)

"""Actual Memory ASGI/Identity/Policy/Audit paths; authored, NOT executed.

The explicit test-only Governance projection grants IAM permissions to the
bootstrap actor. Production defaults do NOT expand that actor's existing role.
"""

import json
import asyncio
import unittest
from dataclasses import replace
from urllib.parse import urlencode

from eaag_control_plane.organization_runtime import create_organization_app
from eaag_control_plane.runtime import ExecutionMode, RuntimeConfig
from eaag_domain.governance import PERMISSIONS, Scope
from eaag_domain.identity import AccountStatus, Principal
from eaag_domain.organizations import MembershipStatus, OrganizationMembership, WorkspaceMembership
from eaag_domain.values import ConcurrencyVersion, OrganizationId, PrincipalReference, PrincipalType, ResourceName
from eaag_identity_adapters.controlled import operator_channel
from eaag_identity_adapters.security import OpaqueTokens


class P01MemoryHTTP(unittest.IsolatedAsyncioTestCase):
    async def test_membership_selector_authorizes_before_search_and_discloses_names_independently(self):
        await self.create_person()
        org, workspace = await self.create_org()
        await self.admit_subject(org["organizationId"])
        code, _ = await self.operation("membership.add", key="op-selector-member", scope=org)
        self.assertEqual(code, 201)
        code, choices = await self.request("/api/v1/iam/users/p01-person/membership-scopes",
            query={"organizationId": org["organizationId"]})
        self.assertEqual(code, 200)
        self.assertEqual(choices["total"], 1)
        self.assertEqual(choices["items"][0]["scope"], workspace)
        state = self.app.management_store.state
        for key, role in tuple(state.roles.items()):
            if role.scope.kind == "workspace" and role.scope.organization_id.value == org["organizationId"]:
                state.roles[key] = replace(role, permissions=tuple(p for p in role.permissions if p != "workspace.read"))
        code, choices = await self.request("/api/v1/iam/users/p01-person/membership-scopes",
            query={"organizationId": org["organizationId"], "search": workspace["workspaceId"]})
        self.assertEqual(code, 200)
        self.assertEqual(choices["items"][0]["label"], workspace["workspaceId"])
        code, _ = await self.request("/api/v1/iam/users/p01-person/membership-scopes",
            query={"organizationId": "foreign-org", "search": workspace["workspaceId"]})
        self.assertEqual(code, 404)

    async def test_real_operator_enrollment_replaces_no_test_callback_or_implicit_bootstrap(self):
        self.app.management_store.platform_permission_reader = None
        code, _ = await self.request("/api/v1/iam/users")
        self.assertEqual(code, 404)
        operator = PrincipalReference("p01-operator", PrincipalType.HUMAN_USER)
        with operator_channel():
            self.app.service.create_local(Principal(
                operator, ResourceName("Operator"), AccountStatus.ACTIVE, ConcurrencyVersion(1),
            ), self.password)
        operator_token = self.app.service.login(operator.principal_id, self.password).token
        from eaag_domain.errors import AuthorizationDenied
        with self.assertRaises(AuthorizationDenied):
            self.app.management_store.enroll_iam_management(operator_token, self.principal, Scope("platform"))
        with operator_channel():
            enrolled = self.app.management_store.enroll_iam_management(operator_token, self.principal, Scope("platform"))
        self.assertEqual(enrolled["outcome"], "committed")
        code, page = await self.request("/api/v1/iam/users")
        self.assertEqual(code, 200)
        self.assertGreaterEqual(page["total"], 2)
        code, feed = await self.request("/api/v1/iam/users/p01-owner/activity")
        self.assertEqual(code, 200)
        self.assertTrue(any(row["action"] == "identity.management.enroll" for row in feed["items"]))
        self.assertFalse(any(permission in {"resource.read", "secret.use"} for role in self.app.management_store.state.roles.values()
                             for permission in role.permissions))

    async def test_preferences_and_activity_are_actual_versioned_source_facts(self):
        await self.create_person()
        code, result = await self.operation("identity.update", key="op-region",
            expectedVersion=1, displayName="New Person",
            preferences={"locale": "fa", "timezone": "Asia/Tehran"})
        self.assertEqual(code, 201)
        self.assertEqual(result["version"], 2)
        code, detail = await self.request("/api/v1/iam/users/p01-person")
        self.assertEqual(code, 200)
        self.assertEqual(detail["preferences"], {"locale": "fa", "timezone": "Asia/Tehran"})
        code, feed = await self.request("/api/v1/iam/users/p01-person/activity")
        self.assertEqual(code, 200)
        self.assertTrue(any(row["action"] == "identity.update" for row in feed["items"]))
        self.assertTrue(all(set(row) == {"auditEventId", "occurredAt", "action", "outcome", "scope"} for row in feed["items"]))

    async def test_credential_bearing_replay_never_rehashes_or_resets_successful_creation(self):
        from unittest.mock import patch
        first = await self.create_person()
        with patch.object(self.app.service.passwords, "hash", side_effect=AssertionError("must not hash replay")):
            code, result = await self.operation("identity.create", displayName="New Person", password="different-value")
        self.assertEqual(code, 201)
        self.assertEqual(first, result)
        token = self.app.service.login("p01-person", self.password).token
        self.assertEqual(self.app.service.validate(token).principal.principal_id, "p01-person")

    async def asyncSetUp(self):
        self.app = create_organization_app(
            RuntimeConfig(ExecutionMode.CONTROLLED_DEVELOPMENT),
            platform_permission_reader=lambda tx, principal: tuple(
                item.permission_id for item in PERMISSIONS if item.scope_type == "platform"
            ),
        )
        self.lifecycle = self.app.runtime.lifespan()
        await self.lifecycle.__aenter__()
        self.password = OpaqueTokens().new()
        self.principal = PrincipalReference("p01-owner", PrincipalType.HUMAN_USER)
        with operator_channel():
            proof = self.app.service.arm("bootstrap")
            self.app.service.bootstrap(proof, self.principal.principal_id,
                                       ResourceName("P01 Owner"), self.password)
            self.app.management_store.approve_initial_administrator(self.principal)
        self.token = self.app.service.login(self.principal.principal_id, self.password).token
        self.cookie = ("eaag_controlled_session=" + self.token.value).encode()

    async def asyncTearDown(self):
        await self.lifecycle.__aexit__(None, None, None)

    async def request(self, path, *, method="GET", body=None, query=None, headers=None, cookie=None):
        sent = []
        async def receive():
            return {"type": "http.request", "body": json.dumps(body).encode() if body is not None else b"",
                    "more_body": False}
        async def send(value):
            sent.append(value)
        values = {b"host": b"127.0.0.1:8765", b"origin": b"http://127.0.0.1:8765",
                  b"x-eaag-csrf": b"1", b"cookie": self.cookie if cookie is None else cookie}
        if body is not None:
            values[b"content-type"] = b"application/json"
        values.update(headers or {})
        await self.app({
            "type": "http", "method": method, "path": path, "raw_path": path.encode(),
            "query_string": urlencode(query or {}).encode(), "client": ("127.0.0.1", 24567),
            "headers": list(values.items()),
        }, receive, send)
        return sent[0]["status"], json.loads(sent[1]["body"])

    async def operation(self, action, target="p01-person", key="op-create", scope=None, **extra):
        return await self.request("/api/v1/iam/operations", method="POST", body={
            "operationId": key, "action": action, "principalId": target,
            "scope": scope or {"type": "platform"}, **extra,
        })

    async def create_person(self):
        code, result = await self.operation("identity.create", displayName="New Person",
                                            password=self.password.value)
        self.assertEqual(code, 201)
        self.assertEqual(set(result), {"operationId", "action", "scope", "principalId", "version", "outcome"})
        return result

    async def admit_subject(self, organization_id, subject="p01-person"):
        operator = PrincipalReference("p01-admitter", PrincipalType.HUMAN_USER)
        with operator_channel():
            with self.app.store.begin() as tx:
                exists = tx.principal(operator.principal_id) is not None
            if not exists:
                self.app.service.create_local(Principal(
                    operator, ResourceName("Admitter"), AccountStatus.ACTIVE, ConcurrencyVersion(1),
                ), self.password)
        operator_token = self.app.service.login(operator.principal_id, self.password).token
        with operator_channel():
            return self.app.management_store.admit_iam_subject(
                operator_token, self.principal, OrganizationId(organization_id),
                PrincipalReference(subject, PrincipalType.HUMAN_USER),
            )

    async def create_org(self):
        code, result = await self.request("/api/v1/organizations", method="POST",
            body={"name": "P01 Org", "administratorId": self.principal.principal_id})
        self.assertEqual(code, 201)
        org_id = result["organization"]["organizationId"]
        ws_id = result["defaultWorkspace"]["workspaceId"]
        # Explicit committed-equivalent synthetic fixture enrolment in Memory only.
        # No fixture is ever applied to PostgreSQL/retained targets by this suite.
        state = self.app.management_store.state
        for key, role in tuple(state.roles.items()):
            if role.scope.organization_id != OrganizationId(org_id):
                continue
            additions = ("membership.manage", "organization.identity.list", "organization.identity.read") \
                if role.scope.kind == "organization" else ("workspace.membership.manage",)
            state.roles[key] = replace(role, permissions=tuple(dict.fromkeys((*role.permissions, *additions))))
        return {"type": "organization", "organizationId": org_id}, {
            "type": "workspace", "organizationId": org_id, "workspaceId": ws_id,
        }

    async def test_creation_directory_profile_receipt_and_reconciliation(self):
        first = await self.create_person()
        code, result = await self.operation("identity.create", displayName="New Person",
                                            password=self.password.value)
        self.assertEqual(code, 201)
        self.assertEqual(result, first)
        code, result = await self.request("/api/v1/iam/users", query={"search": "New Person"})
        self.assertEqual(code, 200)
        self.assertEqual(result["total"], 1)
        self.assertIsNone(result["items"][0]["membershipStatus"])
        code, result = await self.operation("identity.update", key="op-rename", expectedVersion=1,
                                            displayName="Renamed")
        self.assertEqual(code, 201)
        self.assertEqual(result["version"], 2)
        code, result = await self.request("/api/v1/iam/operations/op-rename", query={"action": "identity.update"})
        self.assertEqual(code, 200)
        self.assertEqual(result["version"], 2)
        code, _ = await self.operation("identity.update", key="op-stale", expectedVersion=1,
                                       displayName="Stale")
        self.assertEqual(code, 409)

    async def test_org_workspace_membership_and_independent_lifecycle(self):
        await self.create_person()
        org, workspace = await self.create_org()
        await self.admit_subject(org["organizationId"])
        for key, scope in (("op-org", org), ("op-ws", workspace)):
            code, result = await self.operation("membership.add", key=key, scope=scope)
            self.assertEqual(code, 201)
            self.assertEqual(result["version"], 1)
        code, result = await self.request("/api/v1/iam/users",
            query={"organizationId": org["organizationId"]})
        self.assertEqual(code, 200)
        self.assertEqual(result["total"], 2)
        code, _ = await self.operation("membership.suspend", key="op-suspend", scope=workspace, expectedVersion=1)
        self.assertEqual(code, 201)
        code, _ = await self.operation("membership.reactivate", key="op-reactivate", scope=workspace, expectedVersion=2)
        self.assertEqual(code, 201)
        code, _ = await self.operation("membership.revoke", key="op-revoke", scope=workspace, expectedVersion=3)
        self.assertEqual(code, 201)
        with self.app.store.begin() as tx:
            self.assertEqual(tx.principal("p01-person").status, AccountStatus.ACTIVE)
        state = self.app.management_store.state
        member = state.organization_members[(OrganizationId(org["organizationId"]), "p01-person")]
        self.assertEqual(member.status, MembershipStatus.ACTIVE)
        self.assertFalse(any(a.principal.principal_id == "p01-person" for a in state.assignments))

    async def test_identity_disable_reactivate_never_resurrects_sessions(self):
        await self.create_person()
        token = self.app.service.login("p01-person", self.password).token
        code, _ = await self.operation("identity.suspend", key="op-disable", expectedVersion=1)
        self.assertEqual(code, 201)
        code, _ = await self.operation("identity.reactivate", key="op-enable", expectedVersion=2)
        self.assertEqual(code, 201)
        from eaag_domain.errors import AuthorizationDenied
        with self.assertRaises(AuthorizationDenied):
            self.app.service.validate(token)

    async def test_sessions_safe_metadata_and_revisioned_revoke(self):
        await self.create_person()
        token = self.app.service.login("p01-person", self.password).token
        code, data = await self.request("/api/v1/iam/users/p01-person/sessions")
        self.assertEqual(code, 200)
        session = data["items"][0]
        self.assertNotIn(token.value, json.dumps(data))
        self.assertEqual(set(session), {"sessionId", "issuedAt", "expiresAt", "idleExpiresAt", "revoked", "version", "live"})
        code, _ = await self.operation("identity.sessions.revoke", key="op-session",
                                       expectedVersion=1, sessionId=session["sessionId"])
        self.assertEqual(code, 201)
        code, data = await self.request("/api/v1/iam/users/p01-person/sessions")
        self.assertTrue(data["items"][0]["revoked"])

    async def test_foreign_directory_and_unprivileged_platform_count_are_denied(self):
        await self.create_person()
        code, _ = await self.request("/api/v1/iam/users", query={"organizationId": "foreign-org", "search": "p01"})
        self.assertEqual(code, 404)
        token = self.app.service.login("p01-person", self.password).token
        code, _ = await self.request("/api/v1/iam/users", cookie=("eaag_controlled_session=" + token.value).encode())
        self.assertEqual(code, 404)
        code, _ = await self.request("/api/v1/iam/users/p01-owner/sessions",
                                     cookie=("eaag_controlled_session=" + token.value).encode())
        self.assertEqual(code, 404)

    async def test_self_lockout_is_denied(self):
        code, _ = await self.operation("identity.suspend", target=self.principal.principal_id,
                                       key="op-self", expectedVersion=1)
        self.assertEqual(code, 404)

    async def test_audit_failure_rolls_back_creation_and_receipt(self):
        self.app.store.audit_available = False
        code, _ = await self.operation("identity.create", displayName="Not committed",
                                       password=self.password.value)
        self.assertEqual(code, 503)
        self.app.store.audit_available = True
        with self.app.store.begin() as tx:
            self.assertIsNone(tx.principal("p01-person"))
            self.assertIsNone(tx.management_receipt(self.principal.principal_id, "op-create"))

    async def test_origin_and_asserted_identity_headers_are_denied(self):
        for headers in ({b"origin": b"https://foreign.invalid"}, {b"x-principal-id": b"p01-owner"},
                        {b"authorization": b"Bearer test-only"}):
            code, _ = await self.request("/api/v1/iam/users", headers=headers)
            self.assertEqual(code, 403)

    async def test_post_staging_audit_failure_discards_business_and_receipt(self):
        from eaag_application.identity.management import IdentityCommand
        from eaag_domain.errors import DependencyUnavailable
        self.app.store.audit_available = False
        try:
            with self.assertRaises(DependencyUnavailable):
                self.app.iam.execute(self.token, IdentityCommand(
                    "op-audit", "identity.create", Scope("platform"), "person-audit", None,
                    ResourceName("Not committed"),
                ), self.password)
        finally:
            self.app.store.audit_available = True
        with self.app.store.begin() as tx:
            self.assertIsNone(tx.principal("person-audit"))
            self.assertIsNone(tx.management_receipt(self.principal.principal_id, "op-audit"))

    async def test_last_administrator_and_competing_disables(self):
        await self.create_person()
        code, _ = await self.operation("identity.create", target="p01-second", key="op-second",
                                       displayName="Second Admin", password=self.password.value)
        self.assertEqual(code, 201)
        first = PrincipalReference("p01-person", PrincipalType.HUMAN_USER)
        second = PrincipalReference("p01-second", PrincipalType.HUMAN_USER)
        with operator_channel():
            self.app.management_store.approve_initial_administrator(first)
        code, resources = await self.request("/api/v1/organizations", method="POST",
            body={"name": "Continuity", "administratorId": first.principal_id})
        self.assertEqual(code, 201)
        code, _ = await self.operation("identity.suspend", key="op-last", expectedVersion=1)
        self.assertEqual(code, 404)
        with self.app.store.begin() as tx:
            self.assertEqual(tx.principal(first.principal_id).status, AccountStatus.ACTIVE)
        state = self.app.management_store.state
        org_id = OrganizationId(resources["organization"]["organizationId"])
        state.organization_members[(org_id, second.principal_id)] = OrganizationMembership(
            org_id, second.principal_id, MembershipStatus.ACTIVE, ConcurrencyVersion(1),
        )
        for (workspace_id, principal_id), member in tuple(state.workspace_members.items()):
            if member.organization_id == org_id and principal_id == first.principal_id:
                state.workspace_members[(workspace_id, second.principal_id)] = WorkspaceMembership(
                    org_id, workspace_id, second.principal_id, MembershipStatus.ACTIVE, ConcurrencyVersion(1),
                )
        for assignment in tuple(state.assignments):
            if assignment.scope.organization_id == org_id and assignment.principal == first:
                state.assignments.append(replace(
                    assignment, principal=second,
                    assignment_id=OpaqueTokens().identifier(),
                ))
        from eaag_application.identity.management import IdentityCommand
        from eaag_domain.errors import AuthorizationDenied
        def disable(target):
            try:
                self.app.iam.execute(self.token, IdentityCommand(
                    OpaqueTokens().identifier(), "identity.suspend", Scope("platform"),
                    target, ConcurrencyVersion(1),
                ))
                return "committed"
            except AuthorizationDenied:
                return "denied"
        outcomes = await asyncio.gather(
            asyncio.to_thread(disable, first.principal_id),
            asyncio.to_thread(disable, second.principal_id),
        )
        self.assertCountEqual(outcomes, ["committed", "denied"])

"""ACC-01 real Memory ASGI composition. Authored, not executed; no SQL claim."""

import json
import unittest

from eaag_application.organizations.creation import CreateOrganization
from eaag_control_plane.organization_runtime import create_organization_app
from eaag_control_plane.runtime import ExecutionMode, RuntimeConfig
from eaag_domain.governance import Scope
from eaag_domain.identity import SecretText
from eaag_domain.organizations import OrganizationSettings
from eaag_domain.values import BusinessTimezone, PrincipalReference, PrincipalType, ResourceName
from eaag_identity_adapters.controlled import operator_channel


class ActionAvailabilityHTTP(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.app = create_organization_app(RuntimeConfig(ExecutionMode.CONTROLLED_DEVELOPMENT))
        self.lifespan = self.app.runtime.lifespan()
        await self.lifespan.__aenter__()
        self.actor = PrincipalReference("acc01-actor", PrincipalType.HUMAN_USER)
        with operator_channel():
            proof = self.app.service.arm("bootstrap")
            self.app.service.bootstrap(
                proof, self.actor.principal_id, ResourceName("Actor"),
                SecretText("acc01-synthetic-only-long-password"),
            )
            self.app.management_store.approve_initial_administrator(self.actor)
        issued = self.app.service.login(
            self.actor.principal_id, SecretText("acc01-synthetic-only-long-password"),
            trusted_origin="numeric-loopback",
        )
        self.token = issued.token

    async def asyncTearDown(self):
        await self.lifespan.__aexit__(None, None, None)

    async def request(self, path, *, query=b"", method="GET", token=None):
        sent = []

        async def receive():
            return {"type": "http.request", "body": b"", "more_body": False}

        async def send(value):
            sent.append(value)

        await self.app({
            "type": "http", "method": method, "path": path, "raw_path": path.encode(),
            "query_string": query, "client": ("127.0.0.1", 12345),
            "headers": [
                (b"host", b"127.0.0.1:8765"), (b"origin", b"http://127.0.0.1:8765"),
                (b"x-eaag-csrf", b"1"),
                (b"cookie", b"eaag_controlled_session=" + (token or self.token).value.encode()),
            ],
        }, receive, send)
        return sent[0]["status"], json.loads(sent[1]["body"])

    async def test_platform_hints_are_current_and_do_not_mutate_business_state(self):
        status, body = await self.request("/api/v1/management/actions")
        self.assertEqual((status, body), (200, {"actions": ["organization.create"]}))
        self.assertEqual(self.app.management.contexts(self.token), (Scope("platform"),))

    async def test_foreign_and_missing_resources_are_concealed(self):
        for org in (b"foreign", b"missing"):
            status, body = await self.request(
                "/api/v1/management/actions", query=b"organizationId=" + org,
            )
            self.assertEqual(status, 404)
            self.assertEqual(body["error"]["code"], "not_found")

    async def test_workspace_requires_owner_pair_and_duplicate_selectors_reject(self):
        for query in (
            b"workspaceId=foreign", b"organizationId=a&organizationId=b",
            b"organizationId=a&role=admin", b"organizationId=",
        ):
            status, _ = await self.request("/api/v1/management/actions", query=query)
            self.assertEqual(status, 400)

    async def test_revoked_session_cannot_read_hints(self):
        self.app.service.logout(self.token)
        status, _ = await self.request("/api/v1/management/actions")
        self.assertEqual(status, 401)

    async def test_no_general_administration_or_hint_mutation_endpoint(self):
        self.assertEqual((await self.request("/api/v1/management/actions", method="POST"))[0], 405)
        self.assertEqual((await self.request("/api/v1/management/users"))[0], 404)

    async def test_actual_workspace_owner_pair_is_rechecked_not_selected_by_browser(self):
        created = [
            self.app.management.create_organization(self.token, CreateOrganization(
                ResourceName(name), self.actor,
                OrganizationSettings(BusinessTimezone("UTC"), "en"),
            )) for name in ("First", "Second")
        ]
        first, second = created[0][0], created[1][0]
        workspace = created[0][1]
        status, page = await self.request(
            "/api/v1/organizations", query=b"offset=0&limit=25&search=First",
        )
        self.assertEqual(status, 200)
        self.assertEqual(page["total"], 1)
        self.assertEqual(page["items"][0]["organizationId"], first.organization_id.value)
        status, page = await self.request(
            "/api/v1/organizations", query=b"offset=0&limit=25&search=Second",
        )
        self.assertEqual(status, 200)
        self.assertEqual(page["items"][0]["organizationId"], second.organization_id.value)
        status, page = await self.request(
            f"/api/v1/organizations/{first.organization_id.value}/workspaces",
            query=b"offset=0&limit=25&search=Default+Workspace",
        )
        self.assertEqual(status, 200)
        self.assertEqual(page["items"][0]["workspaceId"], workspace.workspace_id.value)
        good = (
            f"organizationId={first.organization_id.value}"
            f"&workspaceId={workspace.workspace_id.value}"
        ).encode()
        status, body = await self.request("/api/v1/management/actions", query=good)
        self.assertEqual(status, 200)
        self.assertIn("workspace.update", body["actions"])
        mismatched = (
            f"organizationId={second.organization_id.value}"
            f"&workspaceId={workspace.workspace_id.value}"
        ).encode()
        status, body = await self.request("/api/v1/management/actions", query=mismatched)
        self.assertEqual(status, 404)
        self.assertEqual(body["error"]["code"], "not_found")

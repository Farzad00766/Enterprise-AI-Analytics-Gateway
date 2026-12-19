"""Fail-closed durable composition prerequisites; no fixture substitutes SQL PASS."""

import unittest
from types import SimpleNamespace
from unittest.mock import patch

from eaag_control_plane.management_composition import (
    DurableManagementBindings,
    create_durable_management_app,
)
from eaag_control_plane.runtime import ExecutionMode, RuntimeConfig, RuntimeStartupError
from eaag_domain.errors import AuthorizationDenied, InvalidValue
from eaag_persistence.fp005_identity import FP005CanonicalIdentityStore


class DurableCompositionGuards(unittest.TestCase):
    def test_missing_durable_bindings_are_not_memory_fallback(self):
        with self.assertRaises(InvalidValue):
            create_durable_management_app(
                RuntimeConfig(ExecutionMode.CONTROLLED_DEVELOPMENT), None,
            )

    def test_arbitrary_identity_store_and_factory_are_not_accepted(self):
        with self.assertRaises(InvalidValue):
            create_durable_management_app(
                RuntimeConfig(ExecutionMode.CONTROLLED_DEVELOPMENT),
                DurableManagementBindings(object(), lambda *args: object()),
            )

    def test_non_numeric_browser_host_rejected_before_resource_acquisition(self):
        with self.assertRaises(AuthorizationDenied):
            create_durable_management_app(
                RuntimeConfig(ExecutionMode.CONTROLLED_DEVELOPMENT, host="::1"), None,
            )


class IdentityPortFixture(FP005CanonicalIdentityStore):
    """No engine/SQL; test fixture only, never a durable runtime implementation."""

    def __init__(self):
        self.ready = True
        self.closed = 0

    def runtime_ready(self):
        return self.ready

    def close(self):
        self.closed += 1


class ManagementPortFixture:
    persistence_profile = "postgresql"

    def __init__(self, identity_service):
        self.identity_service = identity_service
        self.ready = True
        self.closed = 0

    def begin(self, authentication):
        raise AssertionError("This fixture cannot execute a business transaction")

    def runtime_ready(self):
        return self.ready

    def close(self):
        self.closed += 1


class CompositionLifecycleFakePorts(unittest.IsolatedAsyncioTestCase):
    def create(self):
        identity = IdentityPortFixture()
        service = SimpleNamespace(clock=object(), close=identity.close)
        store = ManagementPortFixture(service)
        with patch(
            "eaag_identity_adapters.controlled.compose",
            return_value=(service, identity, object()),
        ) as composition:
            app = create_durable_management_app(
                RuntimeConfig(ExecutionMode.CONTROLLED_DEVELOPMENT),
                DurableManagementBindings(identity, lambda *args: store),
            )
        composition.assert_called_once()
        self.assertIs(app.service, service)
        self.assertIs(app.management.store, store)
        return app, identity, store

    async def test_one_identity_and_both_lifetimes_close_with_fake_ports(self):
        app, identity, management = self.create()
        async with app.runtime.lifespan():
            self.assertTrue(await app.runtime.ready())
        self.assertEqual((identity.closed, management.closed), (1, 1))

    async def test_management_outage_does_not_restore_memory_readiness(self):
        app, identity, management = self.create()
        async with app.runtime.lifespan():
            management.ready = False
            self.assertFalse(await app.runtime.ready())
            self.assertIs(app.management.store, management)
        self.assertEqual((identity.closed, management.closed), (1, 1))

    async def test_failed_start_closes_both_resources_without_serving(self):
        app, identity, management = self.create()
        management.ready = False
        with self.assertRaises(RuntimeStartupError):
            async with app.runtime.lifespan():
                self.fail("Failed mandatory management readiness admitted startup")
        self.assertEqual((identity.closed, management.closed), (1, 1))

"""H05 composition seam over the accepted Identity and ManagementStore ports.

No credential acquisition, SQL privilege expansion, default store or network
effect at import. Persistence/identity-adapter imports are lazy so ordinary
host module import has no database/framework side effects. The concrete
PostgreSQL adapter is composed explicitly by the ACC-01 runtime factory.
"""

import asyncio
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Callable

from eaag_application.coordination.organization_management import ManagementService
from eaag_domain.errors import AuthorizationDenied, DependencyUnavailable, InvalidValue

from eaag_control_plane.organization_runtime import OrganizationHTTP
from eaag_control_plane.runtime import ApplicationRuntime, ExecutionMode


@dataclass(frozen=True)
class DurableManagementBindings:
    """Trusted composition inputs, never request bodies or executable plugin data."""

    identity_store: object
    management_store_factory: Callable
    iam_store_factory: Callable | None = None


def create_durable_management_app(config, bindings, *, clock=None):
    """Compose exactly one Identity service; never select a fallback profile.

    Caller transfers ownership of the supplied Identity store on entry. The
    management adapter must implement the existing ManagementStore contract,
    plus runtime_ready/close for host lifecycle, and use that same service.
    """
    from eaag_identity_adapters.controlled import compose
    from eaag_identity_adapters.security import OpaqueTokens
    from eaag_persistence.fp005_identity import FP005CanonicalIdentityStore
    from eaag_persistence.memory_management import MemoryManagementStore

    if config.mode is not ExecutionMode.CONTROLLED_DEVELOPMENT or config.host != "127.0.0.1":
        raise AuthorizationDenied("Controlled numeric-loopback composition required")
    if not isinstance(bindings, DurableManagementBindings) or not isinstance(
        bindings.identity_store, FP005CanonicalIdentityStore,
    ):
        raise InvalidValue("Explicit FP005 durable Identity store required")
    if not callable(bindings.management_store_factory):
        raise InvalidValue("Explicit owning ManagementStore factory required")
    service = management = iam = None
    try:
        service, store, participant = compose(
            mode=config.mode.value, clock=clock, store=bindings.identity_store,
        )
        # OrganizationHTTP uses the accepted reference Policy; share that object
        # with the owning adapter rather than composing another Policy service.
        runtime = ApplicationRuntime(config, dependencies=())
        host = OrganizationHTTP(runtime, service, store, participant)
        management = bindings.management_store_factory(
            service, host.policy, OpaqueTokens(), service.clock,
        )
        if (
            management is None or isinstance(management, MemoryManagementStore)
            or getattr(management, "identity_service", None) is not service
            or getattr(management, "persistence_profile", None) != "postgresql"
            or any(not callable(getattr(management, method, None))
                   for method in ("begin", "runtime_ready", "close"))
        ):
            raise InvalidValue("Approved durable management adapter required; no fallback")
        if bindings.iam_store_factory is not None:
            from eaag_application.identity.management import IdentityManagement
            from eaag_persistence.iam_postgresql import PostgreSQLIdentityManagementStore

            iam = bindings.iam_store_factory(service, host.policy, OpaqueTokens(), service.clock)
            if (
                not isinstance(iam, PostgreSQLIdentityManagementStore)
                or iam.identity_service is not service or iam.evaluator is not host.policy
            ):
                raise InvalidValue("Explicit same-service durable IAM composition required")
            host.iam = IdentityManagement(iam, service)

        @asynccontextmanager
        async def dependency():
            try:
                # Both capability/profile checks must succeed at startup.
                if await asyncio.to_thread(store.runtime_ready) is not True:
                    raise DependencyUnavailable("Durable Identity unavailable")
                if await asyncio.to_thread(management.runtime_ready) is not True:
                    raise DependencyUnavailable("Durable Management unavailable")
                if iam is not None and await asyncio.to_thread(iam.runtime_ready) is not True:
                    raise DependencyUnavailable("Durable IAM successor capabilities unavailable")

                async def ready():
                    return (
                        await asyncio.to_thread(store.runtime_ready) is True
                        and await asyncio.to_thread(management.runtime_ready) is True
                        and (iam is None or await asyncio.to_thread(iam.runtime_ready) is True)
                    )

                yield ready
            finally:
                try:
                    if iam is not None:
                        await asyncio.to_thread(iam.close)
                finally:
                    try:
                        await asyncio.to_thread(management.close)
                    finally:
                        service.close()

        runtime = ApplicationRuntime(config, dependencies=(dependency,))
        host.runtime = runtime
        # Health must share the final runtime, not the temporary construction value.
        from eaag_control_plane.http import create_app

        host.health = create_app(runtime)
        host.management_store = management
        host.management = ManagementService(management, service.clock)
        return host
    except BaseException:
        # Preserve the construction failure if either partial-resource cleanup
        # operation also fails; still attempt both independent disposals.
        if iam is not None and callable(getattr(iam, "close", None)):
            try:
                iam.close()
            except BaseException:
                pass
        if management is not None and callable(getattr(management, "close", None)):
            try:
                management.close()
            except BaseException:
                pass
        try:
            if service is not None:
                service.close()
            else:
                bindings.identity_store.close()
        except BaseException:
            pass
        raise

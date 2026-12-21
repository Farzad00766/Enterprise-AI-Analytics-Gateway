"""Organization-owned lifecycle/query orchestration over authoritative transaction ports.

The transport cannot supply a principal, membership, grant, or Policy decision.
Owning adapters resolve them per request. No storage framework, caller role or
Memory implementation detail is imported here.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol, Self

from eaag_domain.errors import (
    AuthorizationDenied,
    DependencyUnavailable,
    InvalidValue,
    InvariantViolation,
    MissingReference,
)
from eaag_domain.governance import Scope
from eaag_domain.identity import AuthenticatedIdentity, SecretText
from eaag_domain.organizations import (
    EffectiveLifecycleStatus,
    LifecycleBlockReason,
    Organization,
    OrganizationSettings,
    OrganizationStatus,
    Workspace,
    WorkspaceHierarchy,
    WorkspacePolicyCompatibility,
    WorkspaceSettings,
    effective_workspace_lifecycle_from_status,
)
from eaag_domain.policy import Effect, Evaluation
from eaag_domain.values import (
    ConcurrencyVersion,
    PrincipalReference,
    PrincipalType,
    ResourceName,
    WorkspaceId,
)

from eaag_application.organizations import CreateOrganization
from eaag_application.reference_data import TIMEZONE_IDS, timezone_dataset


@dataclass(frozen=True)
class Page:
    """Bounds validated before acquisition; filtering occurs before slicing."""

    offset: int = 0
    limit: int = 25
    search: str = ""
    status: str | None = None

    def __post_init__(self):
        if (
            type(self.offset) is not int or not 0 <= self.offset <= 10000
            or type(self.limit) is not int or not 1 <= self.limit <= 100
            or type(self.search) is not str or len(self.search) > 128
            or any(ord(char) < 32 for char in self.search)
            or (
                self.status is not None
                and self.status not in {"active", "suspended", "archived"}
            )
        ):
            raise InvalidValue("Invalid bounded discovery request")


@dataclass(frozen=True)
class WorkspacePathEntry:
    workspace_id: WorkspaceId
    name: ResourceName


@dataclass(frozen=True)
class WorkspaceView:
    workspace: Workspace
    effective_status: EffectiveLifecycleStatus
    blocking_reason: LifecycleBlockReason | None
    parent_workspace_id: WorkspaceId | None
    path: tuple[WorkspacePathEntry, ...]
    path_restricted: bool


class ManagementTransaction(Protocol):
    identity: AuthenticatedIdentity

    def __enter__(self) -> Self: ...
    def __exit__(self, *error) -> None: ...
    def decide(self, action: str, scope: Scope, *, recovery: bool = False) -> Evaluation: ...
    def organization(self, scope: Scope) -> Organization | None: ...
    def organization_status(self, organization_id) -> OrganizationStatus | None: ...
    def workspace(self, scope: Scope) -> Workspace | None: ...
    def workspace_hierarchy(self, scope: Scope) -> WorkspaceHierarchy: ...
    def visible_organizations(self) -> tuple[Organization, ...]: ...
    def visible_workspaces(self, scope: Scope) -> tuple[Workspace, ...]: ...
    def save_organization(self, value: Organization, expected: ConcurrencyVersion) -> None: ...
    def save_workspace(self, value: Workspace, expected: ConcurrencyVersion) -> None: ...
    def audit(self, action: str, scope: Scope, resource_id: str) -> bool: ...
    def commit(self) -> None: ...
    def deny(self, action: str) -> None: ...
    def create_with_default(
        self, command: CreateOrganization,
    ) -> tuple[Organization, Workspace]: ...
    def create_workspace(
        self,
        scope: Scope,
        name: ResourceName,
        parent_workspace_id: WorkspaceId | None = None,
        initial_administrator: PrincipalReference | None = None,
    ) -> Workspace: ...
    def organization_settings_compatible(
        self, organization: Organization, settings: OrganizationSettings,
    ) -> bool: ...
    def workspace_compatibility(
        self, organization: Organization, workspace_id, settings: WorkspaceSettings,
    ) -> WorkspacePolicyCompatibility: ...
    def contexts(self) -> tuple[Scope, ...]: ...
    def workspace_scope(self, workspace_id: WorkspaceId) -> Scope: ...
    def principal_candidates(self, scope: Scope, page: Page) -> tuple[tuple[dict, ...], int]: ...
    def require_timezone_support(self, identifiers: tuple[str, ...]) -> None: ...


class ManagementStore(Protocol):
    def begin(self, authentication: SecretText) -> ManagementTransaction: ...


class ManagementClock(Protocol):
    def now(self) -> datetime: ...


class ManagementService:
    def __init__(self, store: ManagementStore, clock: ManagementClock):
        self.store, self.clock = store, clock

    def reference_timezones(self, authentication: SecretText, at: datetime | None = None):
        # Standard non-sensitive reference metadata; still requires a current
        # authenticated session. It grants no tenant or operational authority.
        with self.store.begin(authentication) as tx:
            tx.require_timezone_support(TIMEZONE_IDS)
            return timezone_dataset(at if at is not None else self.clock.now())

    def discover_principals(self, authentication: SecretText, scope: Scope, page: Page):
        if (
            not isinstance(scope, Scope) or scope.kind != "organization"
            or not isinstance(page, Page) or page.status is not None or page.limit > 25
            or "\x7f" in page.search
        ):
            raise InvalidValue("Bounded organization principal query required")
        with self.store.begin(authentication) as tx:
            self.authorize(tx, "workspace.create", scope)
            # No approval records or eligibility promises leave this projection.
            return tx.principal_candidates(scope, page)

    @staticmethod
    def _require_result(decision, action: str):
        if (
            not isinstance(decision, Evaluation) or decision.effect is not Effect.ALLOW
            or decision.obligations
        ):
            raise AuthorizationDenied("Scoped resource unavailable")

    def _workspace_view(self, tx, workspace: Workspace, organization_status) -> WorkspaceView:
        scope = Scope("workspace", workspace.organization_id, workspace.workspace_id)
        hierarchy = tx.workspace_hierarchy(scope)
        effective = effective_workspace_lifecycle_from_status(
            organization_status, workspace, hierarchy,
        )
        if not hierarchy.valid:
            return WorkspaceView(
                workspace,
                effective.status,
                effective.blocking_reason,
                None,
                (WorkspacePathEntry(workspace.workspace_id, workspace.name),),
                True,
            )
        visible_ancestors: list[WorkspacePathEntry] = []
        restricted = False
        for ancestor in hierarchy.ancestors:
            decision = tx.decide(
                "workspace.read",
                Scope("workspace", workspace.organization_id, ancestor.workspace_id),
                recovery=True,
            )
            allowed = (
                isinstance(decision, Evaluation)
                and decision.effect is Effect.ALLOW
                and not decision.obligations
            )
            if allowed:
                visible_ancestors.append(
                    WorkspacePathEntry(ancestor.workspace_id, ancestor.name)
                )
            else:
                restricted = True
        parent = hierarchy.parent
        parent_id = None
        if parent is not None:
            if any(entry.workspace_id == parent.workspace_id for entry in visible_ancestors):
                parent_id = parent.workspace_id
            else:
                restricted = True
        return WorkspaceView(
            workspace,
            effective.status,
            effective.blocking_reason,
            parent_id,
            (*visible_ancestors, WorkspacePathEntry(workspace.workspace_id, workspace.name)),
            restricted,
        )

    def workspace_view(self, authentication: SecretText, scope: Scope) -> WorkspaceView:
        if not isinstance(scope, Scope) or scope.kind != "workspace":
            raise InvalidValue("Explicit workspace scope required")
        with self.store.begin(authentication) as tx:
            self.authorize(tx, "workspace.read", scope, recovery=True)
            workspace = tx.workspace(scope)
            if workspace is None:
                raise MissingReference("Scoped resource unavailable")
            org_status = tx.organization_status(scope.organization_id)
            return self._workspace_view(tx, workspace, org_status)

    def discover_workspace_views(
        self,
        authentication: SecretText,
        scope: Scope,
        page: Page,
        *,
        parent_workspace_id: WorkspaceId | None = None,
        root_only: bool = False,
    ) -> tuple[tuple[WorkspaceView, ...], int]:
        if (
            not isinstance(scope, Scope) or scope.kind != "organization"
            or not isinstance(page, Page)
            or (parent_workspace_id is not None and root_only)
        ):
            raise InvalidValue("Explicit organization scope and bounded page required")
        with self.store.begin(authentication) as tx:
            self.authorize(tx, "workspace.list", scope, recovery=True)
            if parent_workspace_id is not None:
                if not isinstance(parent_workspace_id, WorkspaceId):
                    raise InvalidValue("Typed parent workspace required")
                parent_scope = Scope("workspace", scope.organization_id, parent_workspace_id)
                parent = tx.workspace(parent_scope)
                if parent is None:
                    raise MissingReference("Scoped resource unavailable")
                self.authorize(tx, "workspace.read", parent_scope, recovery=True)
            values = tx.visible_workspaces(scope)
            selected = []
            for value in values:
                if root_only and value.parent_workspace_id is not None:
                    continue
                if (
                    parent_workspace_id is not None
                    and value.parent_workspace_id != parent_workspace_id
                ):
                    continue
                if page.status is not None and value.status.value != page.status:
                    continue
                if page.search.casefold() not in value.name.value.casefold():
                    continue
                selected.append(value)
            selected.sort(key=lambda item: item.workspace_id.value)
            page_values = selected[page.offset:page.offset + page.limit]
            org_status = tx.organization_status(scope.organization_id)
            views = tuple(
                self._workspace_view(tx, value, org_status) for value in page_values
            )
            return views, len(selected)

    def create_organization(self, authentication: SecretText, command: CreateOrganization):
        if not isinstance(command, CreateOrganization):
            raise InvalidValue("Typed organization command required")
        with self.store.begin(authentication) as tx:
            scope = Scope("platform")
            self.authorize(tx, "organization.create", scope)
            try:
                organization, workspace = tx.create_with_default(command)
            except AuthorizationDenied:
                # The owning transaction must discard staged business state
                # before publishing the canonical security denial.
                tx.deny("organization.create")
                raise
            self.finish(tx, "organization.create", scope, organization.organization_id.value)
            return organization, workspace

    def _create_workspace(
        self,
        authentication: SecretText,
        organization_scope: Scope,
        name: ResourceName,
        parent_workspace_id: WorkspaceId | None = None,
        initial_administrator: PrincipalReference | None = None,
    ) -> tuple[Workspace, WorkspaceView]:
        if (
            not isinstance(organization_scope, Scope)
            or organization_scope.kind != "organization"
            or not isinstance(name, ResourceName)
            or (
                parent_workspace_id is not None
                and not isinstance(parent_workspace_id, WorkspaceId)
            )
            or (
                initial_administrator is not None
                and (
                    not isinstance(initial_administrator, PrincipalReference)
                    or initial_administrator.principal_type is not PrincipalType.HUMAN_USER
                )
            )
        ):
            raise InvalidValue("Explicit organization, parent, name and human initial administrator required")
        with self.store.begin(authentication) as tx:
            self.authorize(tx, "workspace.create", organization_scope)
            parent_view = None
            if parent_workspace_id is not None:
                # A parent link must not disclose or target an unreadable workspace.
                parent_scope = Scope(
                    "workspace", organization_scope.organization_id, parent_workspace_id,
                )
                self.authorize(tx, "workspace.read", parent_scope, recovery=True)
                parent_workspace = tx.workspace(parent_scope)
                if parent_workspace is None:
                    raise MissingReference("Scoped resource unavailable")
                parent_view = self._workspace_view(
                    tx, parent_workspace,
                    tx.organization_status(organization_scope.organization_id),
                )
            workspace = tx.create_workspace(
                organization_scope, name, parent_workspace_id, initial_administrator,
            )
            self.finish(
                tx, "workspace.create",
                Scope("workspace", organization_scope.organization_id, workspace.workspace_id),
                workspace.workspace_id.value,
            )
        parent_path = parent_view.path if parent_view is not None else ()
        view = WorkspaceView(
            workspace,
            EffectiveLifecycleStatus.ACTIVE,
            None,
            parent_workspace_id,
            (*parent_path, WorkspacePathEntry(workspace.workspace_id, workspace.name)),
            parent_view.path_restricted if parent_view is not None else False,
        )
        return workspace, view

    def create_workspace(
        self,
        authentication: SecretText,
        organization_scope: Scope,
        name: ResourceName,
        parent_workspace_id: WorkspaceId | None = None,
        initial_administrator: PrincipalReference | None = None,
    ):
        workspace, _ = self._create_workspace(
            authentication, organization_scope, name, parent_workspace_id,
            initial_administrator,
        )
        return workspace

    def create_workspace_view(
        self,
        authentication: SecretText,
        organization_scope: Scope,
        name: ResourceName,
        parent_workspace_id: WorkspaceId | None = None,
        initial_administrator: PrincipalReference | None = None,
    ) -> WorkspaceView:
        _, view = self._create_workspace(
            authentication, organization_scope, name, parent_workspace_id,
            initial_administrator,
        )
        return view

    def contexts(self, authentication: SecretText):
        with self.store.begin(authentication) as tx:
            return tx.contexts()

    def available_actions(self, authentication: SecretText, scope: Scope) -> tuple[str, ...]:
        """Current presentation hints, never permits for a later mutation.

        Uses the same owning transaction/Policy facts as mutations. A fresh use
        must still reauthorize; no permission claims are accepted from browsers.
        No denied hint is published as a failed business operation or committed.
        """
        if not isinstance(scope, Scope):
            raise AuthorizationDenied("Explicit management scope required")
        actions = {
            "platform": ("organization.create",),
            "organization": (
                "organization.update", "organization.suspend",
                "organization.reactivate", "workspace.create",
            ),
            "workspace": ("workspace.update", "workspace.suspend", "workspace.reactivate"),
        }
        with self.store.begin(authentication) as tx:
            if scope.kind != "platform":
                self.authorize(tx, scope.kind + ".read", scope, recovery=True)
            return tuple(
                action for action in actions[scope.kind]
                if self._available(tx, action, scope)
            )

    @staticmethod
    def _available(tx, action, scope):
        decision = tx.decide(action, scope, recovery=action.endswith(".reactivate"))
        return (
            isinstance(decision, Evaluation) and decision.effect is Effect.ALLOW
            and not decision.obligations
        )

    def workspace_scope(self, authentication: SecretText, workspace_id: WorkspaceId):
        """Internal route binding only; every operation still enforces current Policy."""
        with self.store.begin(authentication) as tx:
            return tx.workspace_scope(workspace_id)

    @staticmethod
    def authorize(tx: ManagementTransaction, action: str, scope: Scope, recovery=False):
        if not isinstance(scope, Scope):
            raise AuthorizationDenied("Explicit context required")
        decision = tx.decide(action, scope, recovery=recovery)
        if (
            not isinstance(decision, Evaluation) or decision.effect is not Effect.ALLOW
            or decision.obligations
        ):
            tx.deny(action)
            # Same safe resource-unavailable disclosure for missing/unauthorized IDs.
            raise AuthorizationDenied("Scoped resource unavailable")

    @staticmethod
    def finish(tx, action, scope, resource_id):
        if tx.audit(action, scope, resource_id) is not True:
            raise DependencyUnavailable("Required canonical Audit unavailable")
        tx.commit()

    def read(self, authentication: SecretText, scope: Scope):
        if not isinstance(scope, Scope) or scope.kind not in {"organization", "workspace"}:
            raise AuthorizationDenied("Explicit tenant resource context required")
        with self.store.begin(authentication) as tx:
            self.authorize(tx, scope.kind + ".read", scope, recovery=True)
            value = tx.organization(scope) if scope.kind == "organization" else tx.workspace(scope)
            if value is None:
                raise MissingReference("Scoped resource unavailable")
            return value

    def discover(self, authentication: SecretText, scope: Scope, page: Page):
        if not isinstance(scope, Scope) or not isinstance(page, Page):
            raise InvalidValue("Explicit scope and bounded page required")
        with self.store.begin(authentication) as tx:
            if scope.kind == "platform":
                # Owning discovery filters each row before search/count/pagination.
                values = tx.visible_organizations()
            elif scope.kind == "organization":
                self.authorize(tx, "workspace.list", scope, recovery=True)
                values = tx.visible_workspaces(scope)
            else:
                raise AuthorizationDenied("Unsupported discovery scope")
            filtered = sorted(
                (
                    value for value in values
                    if (page.status is None or value.status.value == page.status)
                    and page.search.casefold() in value.name.value.casefold()
                ),
                key=lambda v: (
                    v.organization_id.value,
                    v.workspace_id.value if isinstance(v, Workspace) else "",
                ),
            )
            return tuple(filtered[page.offset:page.offset + page.limit]), len(filtered)

    def lifecycle(
        self, authentication: SecretText, scope: Scope, expected: ConcurrencyVersion,
        transition: str,
    ):
        if (
            not isinstance(scope, Scope) or scope.kind not in {"organization", "workspace"}
            or transition not in {"suspend", "reactivate"}
            or not isinstance(expected, ConcurrencyVersion)
        ):
            raise InvalidValue("Invalid lifecycle command")
        action = scope.kind + "." + transition
        with self.store.begin(authentication) as tx:
            self.authorize(tx, action, scope, recovery=transition == "reactivate")
            org = tx.organization(Scope("organization", scope.organization_id))
            if org is None:
                raise MissingReference("Scoped resource unavailable")
            if scope.kind == "organization":
                result = getattr(org, transition)(expected, self.clock.now())
                # Existing idempotent organization suspend has no second write/event.
                if result is org:
                    return result
                tx.save_organization(result, expected)
            else:
                current = tx.workspace(scope)
                if current is None:
                    raise MissingReference("Scoped resource unavailable")
                result = getattr(current, transition)(org, expected, self.clock.now())
                tx.save_workspace(result, expected)
            self.finish(
                tx, action, scope,
                result.workspace_id.value if isinstance(result, Workspace)
                else result.organization_id.value,
            )
            return result

    def update_settings(
        self, authentication: SecretText, scope: Scope, expected: ConcurrencyVersion,
        settings: OrganizationSettings | WorkspaceSettings,
    ):
        if not isinstance(scope, Scope) or scope.kind not in {"organization", "workspace"}:
            raise AuthorizationDenied("Explicit tenant context required")
        expected_type = OrganizationSettings if scope.kind == "organization" else WorkspaceSettings
        if not isinstance(settings, expected_type) or not isinstance(expected, ConcurrencyVersion):
            raise InvalidValue("Typed settings and revision required")
        with self.store.begin(authentication) as tx:
            self.authorize(tx, scope.kind + ".update", scope)
            org = tx.organization(Scope("organization", scope.organization_id))
            if org is None:
                raise MissingReference("Scoped resource unavailable")
            if scope.kind == "organization":
                if tx.organization_settings_compatible(org, settings) is not True:
                    raise AuthorizationDenied("Organization settings compatibility denied")
                result = org.change_settings(settings, expected, self.clock.now())
                if result is org:
                    return result
                tx.save_organization(result, expected)
                resource_id = result.organization_id.value
            else:
                current = tx.workspace(scope)
                if current is None:
                    raise MissingReference("Scoped resource unavailable")
                hierarchy = tx.workspace_hierarchy(scope)
                if not hierarchy.valid:
                    raise InvariantViolation("Invalid workspace hierarchy")
                compatibility = tx.workspace_compatibility(
                    org, current.workspace_id, settings,
                )
                result = current.change_settings(
                    org, settings, expected, self.clock.now(), compatibility,
                    ancestors=hierarchy.ancestors,
                )
                if result is current:
                    return result
                tx.save_workspace(result, expected)
                resource_id = result.workspace_id.value
            self.finish(tx, scope.kind + ".settings.update", scope, resource_id)
            return result

    def rename(
        self, authentication: SecretText, scope: Scope, expected: ConcurrencyVersion,
        name: ResourceName,
    ):
        if not isinstance(name, ResourceName) or not isinstance(expected, ConcurrencyVersion):
            raise InvalidValue("Typed name and revision required")
        if not isinstance(scope, Scope) or scope.kind not in {"organization", "workspace"}:
            raise AuthorizationDenied("Explicit tenant context required")
        with self.store.begin(authentication) as tx:
            self.authorize(tx, scope.kind + ".update", scope)
            org = tx.organization(Scope("organization", scope.organization_id))
            if org is None:
                raise MissingReference("Scoped resource unavailable")
            if scope.kind == "organization":
                result = org.rename(name, expected, self.clock.now())
                tx.save_organization(result, expected)
            else:
                current = tx.workspace(scope)
                if current is None:
                    raise MissingReference("Scoped resource unavailable")
                hierarchy = tx.workspace_hierarchy(scope)
                if not hierarchy.valid:
                    raise InvariantViolation("Invalid workspace hierarchy")
                result = current.rename(
                    org, name, expected, self.clock.now(), ancestors=hierarchy.ancestors,
                )
                tx.save_workspace(result, expected)
            self.finish(
                tx, scope.kind + ".update", scope,
                result.workspace_id.value if isinstance(result, Workspace)
                else result.organization_id.value,
            )
            return result

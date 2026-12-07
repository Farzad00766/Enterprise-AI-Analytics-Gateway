"""Minimal transition facts, not broker messages or audit records."""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from eaag_domain.errors import InvalidValue
from eaag_domain.values import OrganizationId, WorkspaceId, aware_timestamp


class EventType(StrEnum):
    ORGANIZATION_CREATED = "OrganizationCreated"
    ORGANIZATION_SETTINGS_CHANGED = "OrganizationSettingsChanged"
    ORGANIZATION_SUSPENDED = "OrganizationSuspended"
    WORKSPACE_CREATED = "WorkspaceCreated"
    WORKSPACE_SETTINGS_CHANGED = "WorkspaceSettingsChanged"


@dataclass(frozen=True, slots=True)
class OrganizationEvent:
    event_type: EventType
    organization_id: OrganizationId
    occurred_at: datetime
    workspace_id: WorkspaceId | None = None

    def __post_init__(self) -> None:
        aware_timestamp(self.occurred_at)
        if not isinstance(self.event_type, EventType) or not isinstance(
            self.organization_id, OrganizationId
        ):
            raise InvalidValue("A typed event and organization reference are required")
        workspace_event = self.event_type in {
            EventType.WORKSPACE_CREATED,
            EventType.WORKSPACE_SETTINGS_CHANGED,
        }
        if workspace_event != isinstance(self.workspace_id, WorkspaceId):
            raise InvalidValue("Event workspace scope does not match the transition")

"""Immutable shared values actually used by Organization and Workspace."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError, available_timezones

from eaag_domain.errors import ConcurrencyConflict, DependencyUnavailable, InvalidValue

_IDENTIFIER = re.compile(r"[a-z][a-z0-9._-]{0,127}")


def identifier(value: str) -> None:
    if not isinstance(value, str) or _IDENTIFIER.fullmatch(value) is None:
        raise InvalidValue("Identifier does not match the canonical grammar")


def bounded_text(value: str) -> None:
    if not isinstance(value, str) or not 1 <= len(value) <= 512:
        raise InvalidValue("Text must contain between 1 and 512 characters")


def aware_timestamp(value: datetime) -> None:
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise InvalidValue("Timestamp must be timezone-aware")
    if isinstance(value.tzinfo, ZoneInfo) and (
        value.replace(fold=0).utcoffset() != value.replace(fold=1).utcoffset()
    ):
        raise InvalidValue("Ambiguous or nonexistent local timestamp; use UTC or a fixed offset")


@dataclass(frozen=True, slots=True)
class OrganizationId:
    value: str

    def __post_init__(self) -> None:
        identifier(self.value)


@dataclass(frozen=True, slots=True)
class WorkspaceId:
    value: str

    def __post_init__(self) -> None:
        identifier(self.value)


@dataclass(frozen=True, slots=True)
class ResourceName:
    value: str

    def __post_init__(self) -> None:
        bounded_text(self.value)


@dataclass(frozen=True, slots=True)
class BusinessTimezone:
    value: str

    def __post_init__(self) -> None:
        bounded_text(self.value)
        try:
            ZoneInfo(self.value)
        except ZoneInfoNotFoundError as exc:
            if not available_timezones():
                raise DependencyUnavailable("IANA timezone data is unavailable") from exc
            raise InvalidValue("Unknown IANA business timezone") from exc
        except ValueError as exc:
            raise InvalidValue("Invalid IANA timezone key") from exc


@dataclass(frozen=True, slots=True)
class ConcurrencyVersion:
    value: int

    def __post_init__(self) -> None:
        if type(self.value) is not int or self.value < 1:
            raise InvalidValue("Concurrency version must be a positive integer")

    def require(self, expected: ConcurrencyVersion) -> None:
        if not isinstance(expected, ConcurrencyVersion) or expected != self:
            raise ConcurrencyConflict("Expected version does not match")

    def next(self) -> ConcurrencyVersion:
        return ConcurrencyVersion(self.value + 1)


class PrincipalType(StrEnum):
    HUMAN_USER = "human-user"
    SERVICE_ACCOUNT = "service-account"
    EXTERNAL_APPLICATION = "external-application"
    MCP_CLIENT = "mcp-client"
    RUNTIME_IDENTITY = "runtime-identity"


@dataclass(frozen=True, slots=True)
class PrincipalReference:
    principal_id: str
    principal_type: PrincipalType

    def __post_init__(self) -> None:
        identifier(self.principal_id)
        if not isinstance(self.principal_type, PrincipalType):
            raise InvalidValue("Unknown principal type")


@dataclass(frozen=True, slots=True)
class ResourceReference:
    resource_id: str
    revision: str

    def __post_init__(self) -> None:
        identifier(self.resource_id)
        identifier(self.revision)

"""Scoped SQLAlchemy adapters. Transaction ownership remains with the UoW."""

import re
from collections.abc import Callable
from typing import Any

from eaag_application.organizations.ports import OrganizationScope
from eaag_domain.errors import (
    AuthorizationDenied,
    ConcurrencyConflict,
    DependencyUnavailable,
    InvariantViolation,
    MissingReference,
    ScopeMismatch,
)
from eaag_domain.organizations import (
    Organization,
    OrganizationRepository,
    Workspace,
    WorkspaceRepository,
)
from eaag_domain.values import ConcurrencyVersion, WorkspaceId
from sqlalchemy import Connection, Table, insert, select, update
from sqlalchemy.exc import DBAPIError, IntegrityError, SQLAlchemyError

from eaag_persistence.acc01_diagnostics import safe_authorization_metadata
from eaag_persistence.diagnostics import record_test_failure
from eaag_persistence.mapping import (
    organization_domain,
    organization_record,
    workspace_domain,
    workspace_record,
)
from eaag_persistence.tables import organizations, workspaces

_SAFE_SQLSTATE = re.compile(r"^[0-9A-Z]{5}$")
_SAFE_TOKEN = re.compile(r"^[a-z][a-z0-9._-]{0,127}$")
_MAX_CAUSE_CHAIN = 8
_SQLSTATE_CATEGORIES = {
    "23505": "unique_violation",
    "23514": "check_violation",
    "23503": "foreign_key_violation",
    "23502": "not_null_violation",
    "42501": "insufficient_privilege",
    "40001": "serialization_failure",
    "40P01": "deadlock",
    "55P03": "lock_unavailable",
    "53000": "capacity_exhausted",
    "22P02": "invalid_text_representation",
    "22023": "invalid_parameter_value",
    "42883": "undefined_function",
    "42P01": "undefined_table",
    "42703": "undefined_column",
    "42601": "syntax_error",
}
_TYPE_CATEGORIES = {
    "IntegrityError": "integrity_error",
    "DBAPIError": "dbapi_error",
    "SQLAlchemyError": "sqlalchemy_error",
    "InvalidTextRepresentation": "invalid_text_representation",
    "UndefinedFunction": "undefined_function",
    "CheckViolation": "check_violation",
    "UniqueViolation": "unique_violation",
    "ForeignKeyViolation": "foreign_key_violation",
    "NotNullViolation": "not_null_violation",
    "InsufficientPrivilege": "insufficient_privilege",
    "SerializationFailure": "serialization_failure",
    "DeadlockDetected": "deadlock",
    "LockNotAvailable": "lock_unavailable",
    "RaiseException": "raise_exception",
    "InvalidParameterValue": "invalid_parameter_value",
    "OperationalError": "operational_error",
    "DataError": "data_error",
    "ProgrammingError": "programming_error",
    "InternalError": "internal_error",
    "InterfaceError": "interface_error",
}
_TOP_LEVEL_CATEGORIES = {
    IntegrityError: "integrity_error",
    DBAPIError: "dbapi_error",
    SQLAlchemyError: "sqlalchemy_error",
}


def _safe_text(getter, pattern):
    try:
        value = getter()
    except BaseException:
        return None
    return value if isinstance(value, str) and pattern.fullmatch(value) else None


def _node_category(node, *, top_level=False):
    for kind, category in _TOP_LEVEL_CATEGORIES.items():
        if isinstance(node, kind):
            return category
    name = _safe_text(lambda: type(node).__name__, _SAFE_TOKEN)
    if name is not None and name in _TYPE_CATEGORIES:
        return _TYPE_CATEGORIES[name]
    return "unexpected_exception" if top_level else "driver_error"


def _node_sqlstate(node):
    candidates = []
    try:
        diagnostic = getattr(node, "diagnostic", None)
    except BaseException:
        diagnostic = None
    if isinstance(diagnostic, dict):
        candidates.append(diagnostic.get("sqlstate"))
    for getter in (
        lambda: getattr(node, "sqlstate", None),
        lambda: getattr(getattr(node, "diag", None), "sqlstate", None),
    ):
        try:
            candidates.append(getter())
        except BaseException:
            continue
    for value in candidates:
        if isinstance(value, str) and _SAFE_SQLSTATE.fullmatch(value):
            return value
    return None


def _safe_diagnostic(error, *, translation, capability):
    """Bounded structural facts only; never driver messages, SQL or parameters."""
    try:
        nodes = []
        seen = set()
        queue = [error]
        while queue and len(nodes) < _MAX_CAUSE_CHAIN:
            node = queue.pop(0)
            if node is None or id(node) in seen:
                continue
            seen.add(id(node))
            nodes.append(node)
            for getter in (
                lambda current=node: getattr(current, "orig", None),
                lambda current=node: getattr(current, "__cause__", None),
                lambda current=node: getattr(current, "__context__", None),
            ):
                try:
                    candidate = getter()
                except BaseException:
                    continue
                if candidate is not None and id(candidate) not in seen:
                    queue.append(candidate)
        if not nodes:
            nodes = [error]
        sqlstate = None
        for node in nodes:
            sqlstate = _node_sqlstate(node)
            if sqlstate is not None:
                break
        chain = []
        for index, node in enumerate(nodes):
            category = _node_category(node, top_level=index == 0)
            if category not in chain:
                chain.append(category)
            if len(chain) >= _MAX_CAUSE_CHAIN:
                break
        if sqlstate is not None and sqlstate in _SQLSTATE_CATEGORIES:
            sql_category = _SQLSTATE_CATEGORIES[sqlstate]
            if sql_category not in chain:
                chain.append(sql_category)
            chain = chain[:_MAX_CAUSE_CHAIN]
        contract = capability if (
            isinstance(capability, str) and _SAFE_TOKEN.fullmatch(capability)
        ) else "owned-persistence"
        return {
            "sqlstate": sqlstate,
            "exceptionCategory": _node_category(error, top_level=True),
            "translationCategory": translation,
            "contractId": contract,
            "dependencyComponentId": "eaag_persistence.repositories",
            "causeChain": tuple(chain),
        }
    except BaseException:
        return {
            "sqlstate": None,
            "exceptionCategory": "unexpected_exception",
            "translationCategory": translation,
            "contractId": "owned-persistence",
            "dependencyComponentId": "eaag_persistence.repositories",
            "causeChain": (),
        }


def database_call[T](operation: Callable[[], T], *, capability: str = "owned-persistence") -> T:
    try:
        return operation()
    except IntegrityError as error:
        record_test_failure(error, capability)
        metadata = _safe_diagnostic(
            error, translation="invalid_state", capability=capability,
        )
        code = metadata.get("sqlstate")
        if code == "23505":
            translated = ConcurrencyConflict("Resource conflict")
            metadata["translationCategory"] = "conflict"
        elif code == "23503":
            translated = MissingReference("Required reference is unavailable")
            metadata["translationCategory"] = "missing_reference"
        else:
            translated = InvariantViolation("Persistence constraint rejected the change")
        try:
            translated.diagnostic = metadata
        except BaseException:
            pass
        try:
            translated.authorization_diagnostic = safe_authorization_metadata(error)
        except BaseException:
            pass
        raise translated from None
    except DBAPIError as error:
        record_test_failure(error, capability)
        metadata = _safe_diagnostic(
            error, translation="dependency_unavailable", capability=capability,
        )
        code = metadata.get("sqlstate")
        if code in {"40001", "40P01"}:
            translated = ConcurrencyConflict(
                "Transaction concurrency conflict; no automatic retry"
            )
            metadata["translationCategory"] = "conflict"
        elif code == "42501":
            translated = AuthorizationDenied("Database operation denied")
            metadata["translationCategory"] = "authorization_denied"
        else:
            translated = DependencyUnavailable("Persistence operation failed")
        try:
            translated.diagnostic = metadata
        except BaseException:
            pass
        try:
            translated.authorization_diagnostic = safe_authorization_metadata(error)
        except BaseException:
            pass
        raise translated from None
    except SQLAlchemyError as error:
        translated = DependencyUnavailable("Persistence operation failed")
        try:
            translated.diagnostic = _safe_diagnostic(
                error, translation="dependency_unavailable", capability=capability,
            )
            translated.authorization_diagnostic = safe_authorization_metadata(error)
        except BaseException:
            pass
        raise translated from None


class _Repository:
    def __init__(
        self, connection: Connection, scope: OrganizationScope, require_active: Callable[[], None]
    ) -> None:
        if not isinstance(scope, OrganizationScope):
            raise ScopeMismatch("Organization scope is required")
        self._connection = connection
        self._scope = scope
        self._require_active = require_active

    def _database[T](self, operation: Callable[[], T]) -> T:
        try:
            return database_call(operation)
        except BaseException:
            # A caller catching a database failure cannot later "commit" an
            # aborted PostgreSQL transaction and mistake implicit rollback for success.
            self._connection.rollback()
            raise

    def _scope_check(self, value: Organization | Workspace) -> None:
        self._require_active()
        if value.organization_id != self._scope.organization_id:
            raise ScopeMismatch("Resource scope does not match")

    def _save(
        self, table: Table, record: dict[str, Any], expected: ConcurrencyVersion, key: str
    ) -> None:
        if record["version"] != expected.next().value:
            raise ConcurrencyConflict("Update must increment the expected version")
        # Identity, owner and creation metadata are never part of SET. The atomic
        # WHERE checks them too, so forged reconstituted snapshots cannot rewrite them.
        immutable = {key, "organization_id", "owner_id", "owner_type", "created_at"}
        conditions = [
            table.c.organization_id == self._scope.organization_id.value,
            table.c[key] == record[key],
            table.c.version == expected.value,
            table.c.owner_id == record["owner_id"],
            table.c.owner_type == record["owner_type"],
            table.c.created_at == record["created_at"],
            table.c.updated_at <= record["updated_at"],
        ]
        if "parent_workspace_id" in table.c:
            immutable.add("parent_workspace_id")
            conditions.append(
                table.c.parent_workspace_id.is_not_distinct_from(record.get("parent_workspace_id"))
            )
        statement = (
            update(table)
            .where(*conditions)
            .values(
                {
                    name: value
                    for name, value in record.items()
                    if name not in immutable
                }
            )
        )
        if self._database(lambda: self._connection.execute(statement)).rowcount != 1:
            self._connection.rollback()
            raise ConcurrencyConflict("Resource unavailable or expected version conflicts")


class PostgresOrganizationRepository(_Repository, OrganizationRepository):
    def __init__(
        self,
        connection: Connection,
        scope: OrganizationScope,
        require_active: Callable[[], None],
        *,
        platform_insert: bool = False,
    ) -> None:
        super().__init__(connection, scope, require_active)
        self._platform_insert = platform_insert

    def get(self) -> Organization | None:
        self._require_active()
        row = self._database(
            lambda: self._connection.execute(
                select(organizations).where(
                    organizations.c.organization_id == self._scope.organization_id.value
                )
            )
            .mappings()
            .one_or_none()
        )
        return organization_domain(dict(row)) if row is not None else None

    def add(self, organization: Organization) -> None:
        self._scope_check(organization)
        if not self._platform_insert:
            raise AuthorizationDenied(
                "Organization insertion requires explicit platform test access"
            )
        self._database(
            lambda: self._connection.execute(
                insert(organizations).values(organization_record(organization))
            )
        )

    def save(self, organization: Organization, expected: ConcurrencyVersion) -> None:
        self._scope_check(organization)
        self._save(organizations, organization_record(organization), expected, "organization_id")


class PostgresWorkspaceRepository(_Repository, WorkspaceRepository):
    def get(self, workspace_id: WorkspaceId) -> Workspace | None:
        self._require_active()
        row = self._database(
            lambda: self._connection.execute(
                select(workspaces).where(
                    workspaces.c.organization_id == self._scope.organization_id.value,
                    workspaces.c.workspace_id == workspace_id.value,
                )
            )
            .mappings()
            .one_or_none()
        )
        # Match the existing fake's sanitized foreign-reference outcome, without
        # querying foreign rows: unavailable IDs (missing OR foreign) are concealed.
        if row is None:
            return None
        return workspace_domain(dict(row))

    def add(self, workspace: Workspace) -> None:
        self._scope_check(workspace)
        self._database(
            lambda: self._connection.execute(insert(workspaces).values(workspace_record(workspace)))
        )

    def save(self, workspace: Workspace, expected: ConcurrencyVersion) -> None:
        self._scope_check(workspace)
        self._save(workspaces, workspace_record(workspace), expected, "workspace_id")

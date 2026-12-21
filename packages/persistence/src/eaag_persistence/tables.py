"""Private SQLAlchemy Core record shape. Reviewed Alembic DDL owns constraints."""

from typing import Any

from sqlalchemy import BigInteger, Column, DateTime, MetaData, String, Table
from sqlalchemy.dialects.postgresql import JSONB

metadata = MetaData(schema="organization")


def common_columns() -> list[Column[Any]]:
    return [
        Column("organization_id", String(128), nullable=False),
        Column("name", String(512), nullable=False),
        Column("owner_id", String(128), nullable=False),
        Column("owner_type", String(32), nullable=False),
        Column("status", String(16), nullable=False),
        Column("version", BigInteger, nullable=False),
        Column("created_at", DateTime(timezone=True), nullable=False),
        Column("updated_at", DateTime(timezone=True), nullable=False),
    ]


organizations = Table(
    "organizations",
    metadata,
    *common_columns(),
    Column("business_timezone", String(512), nullable=False),
    Column("locale", String(512), nullable=False),
    Column("retention_policy_ref", String(128)),
    Column("locality_policy_ref", String(128)),
)
workspaces = Table(
    "workspaces",
    metadata,
    Column("workspace_id", String(128), nullable=False),
    *common_columns(),
    Column("business_timezone", String(512)),
    Column("policy_refs", JSONB, nullable=False),
    Column("parent_workspace_id", String(128)),
)

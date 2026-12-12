"""Restricted proof of identity for the independent Policy fixture target."""

import re
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from pathlib import Path

from audit_lease_evidence import decode_json
from eaag_persistence.configuration import DATABASE, MARKER, TestDatabase, verify_target
from slice072_catalog import AFTER, capture
from sqlalchemy import event, text

PORT = 55436
VERSION = 170007
ROLES = {
    "coordination": "eaag_s041_coordination",
    "identity": "eaag_s03_identity",
    "migrator": "eaag_s02_migrator",
    "runtime": "eaag_s02_runtime",
    "access": "eaag_s04_access",
    "platform": "eaag_s02_platform",
    "context": "eaag_s051_context",
}
_active = ContextVar("slice0726_policy_target", default=None)


@dataclass(frozen=True)
class PolicyTarget:
    target_id: str
    connections: dict = field(repr=False)

    def __post_init__(self):
        if (
            not re.fullmatch(r"[a-f0-9]{32}", self.target_id)
            or self.connections.keys() != ROLES.keys()
        ):
            raise ValueError("unapproved-policy-target-config")
        for key in ROLES:
            self.connection(key)

    def connection(self, key):
        target = TestDatabase(self.connections[key], MARKER, pool_size=4)
        url = target.parsed()
        if (url.host, url.port, url.database, url.username) != (
            "127.0.0.1",
            PORT,
            DATABASE,
            ROLES[key],
        ) or not url.password:
            raise ValueError("policy-target-address-or-role-mismatch")
        return target

    @property
    def identity(self):
        return {"targetId": self.target_id, "port": PORT, "database": DATABASE, "version": VERSION}

    def engine(self, key):
        engine = self.connection(key).engine()

        @event.listens_for(engine, "connect")
        def verify_cluster(driver, _):
            with driver.cursor() as cursor:
                cursor.execute(
                    "SELECT current_setting('server_version_num')::integer,"
                    " EXISTS(SELECT 1 FROM pg_roles WHERE rolname=%s AND NOT rolcanlogin)",
                    ("s0726_target_" + self.target_id,),
                )
                found = cursor.fetchone()
            driver.rollback()
            if found != (VERSION, True):
                raise ValueError("isolated-policy-target-identity-mismatch")

        try:
            verify_target(engine, ROLES[key])
        except Exception:
            engine.dispose()
            raise
        return engine


def load_target(path):
    p = Path(path).resolve()
    if ".slice02-test" in (part.casefold() for part in p.parts):
        raise ValueError("canonical-configuration-is-forbidden")
    data = decode_json(p.read_bytes())
    if data.keys() != {"targetId", "connections"}:
        raise ValueError("unexpected-policy-target-config-fields")
    return PolicyTarget(data["targetId"], data["connections"])


@contextmanager
def policy_execution(target):
    token = _active.set(target)
    try:
        yield
    finally:
        _active.reset(token)


def current_target():
    target = _active.get()
    if target is None:
        raise ValueError("isolated-policy-execution-authorization-required")
    return target


def read_policy(target):
    engine = target.engine("migrator")
    try:
        with engine.connect() as c:
            c.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"))
            c.execute(text("SET LOCAL statement_timeout='5s'"))
            return capture(c, AFTER)
    finally:
        engine.dispose()

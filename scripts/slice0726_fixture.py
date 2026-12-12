"""Fixture authority scoped to one owner-authorized runner invocation."""

import os
import re
from contextlib import contextmanager
from contextvars import ContextVar

from eaag_persistence.configuration import DATABASE, verify_target

_legacy = ContextVar("slice0726_legacy", default=None)


@contextmanager
def legacy_execution(stage, run):
    if stage not in {"postgresql", "combined"} or not re.fullmatch(r"[1-9][0-9]{0,15}", run):
        raise ValueError("unapproved-legacy-fixtures")
    token = _legacy.set(run)
    try:
        yield
    finally:
        _legacy.reset(token)


def require_legacy_fixture(engine, method):
    run = _legacy.get()
    if (
        run is None
        or os.environ.get("EAAG_SLICE02_RUN_ID") != run
        or not re.fullmatch(r"test_[a-z0-9_]{1,100}", method)
    ):
        raise ValueError("legacy-fixture-consent-or-run-scope-required")
    url = engine.url
    if (url.host, url.port, url.database, url.username) != (
        "127.0.0.1",
        55432,
        DATABASE,
        "eaag_s02_migrator",
    ):
        raise ValueError("unexpected-legacy-fixture-target")
    verify_target(engine, "eaag_s02_migrator")
    return run

"""Explicit independent FP004 final-store acquisition; historical path untouched."""

import json
import re
from pathlib import Path

from eaag_domain.errors import AuthorizationDenied, DependencyUnavailable
from sqlalchemy import create_engine
from sqlalchemy.engine import URL

from eaag_persistence.fp004_final_target import (
    DATABASE,
    MARKER,
    ROLE,
    FP004FinalTargetVerifier,
)
from eaag_persistence.fp004_identity import CanonicalIdentityStore


def acquire_final_store(port, credential_file):
    root = Path(__file__).resolve().parents[4]
    path = Path(credential_file).resolve()
    if (
        path.is_relative_to(root) or path.name != "runtime.json"
        or not re.fullmatch(r"fp004-final-[a-f0-9]{32}", path.parent.name)
        or any(part.lower().startswith(".slice") for part in path.parts)
    ):
        raise AuthorizationDenied("Dedicated external FP004 final credentials required")
    engine = None
    try:
        value = json.loads(path.read_text("utf-8"))
        if (
            set(value) != {"marker", "database", "role", "port", "password"}
            or value["marker"] != MARKER or value["database"] != DATABASE
            or value["role"] != ROLE or value["port"] != port
            or type(value["password"]) is not str or len(value["password"]) < 32
        ):
            raise AuthorizationDenied("Invalid dedicated FP004 final configuration")
        engine = create_engine(
            URL.create(
                "postgresql+psycopg", username=ROLE, password=value["password"],
                host="127.0.0.1", port=port, database=DATABASE,
            ),
            pool_size=4, max_overflow=0, pool_timeout=5,
            pool_reset_on_return="rollback", hide_parameters=True, echo=False,
            connect_args={
                "connect_timeout": 5,
                "options": "-c client_encoding=UTF8 -c statement_timeout=5000",
            },
        )
        value.clear()
        store = CanonicalIdentityStore(
            engine, port=port, target="fp004",
            verifier=FP004FinalTargetVerifier(port),
            audit_contract="fp004-legacy",
        )
        store.verify()
        return store
    except Exception:
        if engine is not None:
            engine.dispose()
        raise DependencyUnavailable(
            "Dedicated FP004 final configuration or target unavailable"
        ) from None

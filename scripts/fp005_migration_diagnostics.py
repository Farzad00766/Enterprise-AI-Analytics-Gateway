"""Sanitized migration diagnostics, no DB/network/credential acquisition on import."""

import hashlib
import re
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VERSIONS = ROOT / "infrastructure/database/migrations/versions"


def sanitize(value, secrets=(), limit=1400):
    if not isinstance(value, str):
        return None
    for secret in secrets:
        if isinstance(secret, str) and secret:
            value = value.replace(secret, "[redacted]")
    value = re.sub(r"\b(?:postgres(?:ql)?(?:\+\w+)?|https?)://[^\s]+", "[redacted-uri]",
                   value, flags=re.IGNORECASE)
    value = re.sub(
        r"\b(password|passwd|token|secret|dsn|credential)\s*[:=]\s*[^\s,;]+",
        r"\1=[redacted]", value, flags=re.IGNORECASE,
    )
    # Never retain literal values from a server query/context or SQL excerpt.
    value = re.sub(r"'(?:''|[^'])*'", "'[redacted-literal]'", value)
    value = re.sub(r"\b[A-Za-z0-9_+/=-]{32,}\b", "[redacted-opaque]", value)
    value = "".join(c if c in "\n\t" or ord(c) >= 32 else "?" for c in value)
    return value[:limit]


def position(value):
    try:
        result = int(value)
    except (TypeError, ValueError):
        return None
    return result if 0 < result <= 10000000 else None


def migration_diagnostic(error, secrets=()):
    original = getattr(error, "orig", error)
    diag = getattr(original, "diag", None)
    statement = getattr(error, "statement", None)
    matched, source = None, None
    # Only excerpts from exact version-controlled migration source, never arbitrary
    # SQL/parameters or errors in credential provisioning statements.
    if isinstance(statement, str):
        for path in VERSIONS.glob("*.sql"):
            text = path.read_text(encoding="utf-8")
            if statement == text or statement == text.replace("%", "%%"):
                matched, source = path, text
                break
    wrapper = None
    for frame in traceback.extract_tb(error.__traceback__):
        path = Path(frame.filename).resolve()
        if path.parent == VERSIONS.resolve() and path.suffix == ".py":
            wrapper = path
    identified = matched or wrapper
    revision = None
    if identified is not None:
        match = re.match(r"((?:fp\d+|s\d+)_\d+)_", identified.name)
        revision = match.group(1) if match else None
    statement_pos = position(getattr(diag, "statement_position", None))
    internal_pos = position(getattr(diag, "internal_position", None))
    location = None
    if source and statement_pos and statement_pos <= len(source) + 1:
        index = statement_pos - 1
        prefix = source[:index]
        location = {
            "basis": "statement_position in exact migration SQL (1-based characters)",
            "line": prefix.count("\n") + 1,
            "column": len(prefix.rsplit("\n", 1)[-1]) + 1,
            "excerpt": sanitize(source[max(0, index - 140):index + 140], secrets),
        }
    # Internal positions refer to PostgreSQL's internal query, not necessarily
    # the outer CREATE statement. Do not fabricate an outer-source mapping.
    internal_query = getattr(diag, "internal_query", None)
    internal_location = None
    if source and isinstance(internal_query, str) and internal_pos:
        index = internal_pos - 1
        if index <= len(internal_query):
            internal_location = {
                "basis": "internal_position in server internal query, NOT outer file",
                "excerpt": sanitize(internal_query[max(0, index - 140):index + 140], secrets),
            }
    state = getattr(original, "sqlstate", None)
    safe_state = state if isinstance(state, str) and re.fullmatch(r"[0-9A-Z]{5}", state) else None
    known_source = source is not None
    return {
        "category": "MIGRATION_EXECUTION_FAILURE" if identified else "UNCLASSIFIED_FAILURE",
        "failedRevision": revision,
        "migrationSource": identified.relative_to(ROOT).as_posix() if identified else None,
        "sourceSqlSha256": hashlib.sha256(source.encode()).hexdigest() if source else None,
        "sqlstate": safe_state,
        "primary": sanitize(getattr(diag, "message_primary", None), secrets)
        if known_source else "[withheld: SQL not an exact migration source]",
        "detail": sanitize(getattr(diag, "message_detail", None), secrets)
        if known_source else None,
        "hint": sanitize(getattr(diag, "message_hint", None), secrets)
        if known_source else None,
        "context": sanitize(getattr(diag, "context", None), secrets)
        if known_source else None,
        "statementPosition": statement_pos,
        "internalPosition": internal_pos,
        "statementLocation": location,
        "internalLocation": internal_location,
        "sqlParameterValuesIncluded": False,
    }


class MigrationExecutionFailure(RuntimeError):
    def __init__(self, evidence):
        super().__init__("Migration execution failed; sanitized evidence attached")
        self.evidence = evidence

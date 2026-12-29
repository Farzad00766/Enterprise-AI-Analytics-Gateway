"""Bounded Owner preparation diagnostics and authenticated Audit read adapter."""
import inspect
import re
import sys
import traceback
from contextlib import contextmanager
from pathlib import Path

from sqlalchemy import URL, text

from acc01_migrate import ROOT, _engine, read_secret
from eaag_persistence.acc01_diagnostics import safe_sqlstate
from eaag_persistence.iam_isolated_target import IsolatedTargetVerifier
from isolated_validation import persist, require

HISTORY_SQL = frozenset({
    "SELECT upper_sequence,upper_digest FROM audit.fp005_platform_history_bound()",
    "SELECT * FROM audit.fp005_platform_history_page(:after,:limit,:upper)",
})


def repository_location(frames):
    for filename, line in reversed(frames):
        path = Path(filename).resolve()
        if path.is_relative_to(ROOT.resolve()):
            relative = path.relative_to(ROOT.resolve())
            if relative.parts and relative.parts[0] in {
                "scripts", "packages", "apps", "tests", "infrastructure",
            }:
                return {"path": relative.as_posix(), "line": line}
    return {"path": None, "line": None}


class PreparationTrace:
    """Fresh, candidate-bound evidence; never a resume/adoption mechanism."""

    def __init__(self, directory, ownership, *, upgrade=False):
        self.path = Path(directory) / (
            "upgrade-diagnostics.json" if upgrade else "preparation-diagnostics.json"
        )
        require(not self.path.exists() and not self.path.is_symlink(),
                "prepare-diagnostics-already-exist-no-retry")
        self.value = {
            "schemaVersion": "iam-p01-preparation-diagnostics-v1",
            "runId": ownership["runId"], "candidateSha256": ownership["candidateSha256"],
            "operation": "prepare-entry", "migration": None,
            "transactions": {}, "checkpoints": [], "status": "in-progress",
            "productionAllowed": False,
        }
        self.save()

    def save(self):
        persist(self.path, self.value)

    def operation(self, operation):
        require(isinstance(operation, str) and re.fullmatch(
            r"(?:installer-[a-z-]+|migration-(?:s[0-9]+|fp00[45]|acc01)-[0-9]{3}|"
            r"prepare-[a-z-]+|upgrade-[a-z0-9-]+|schema-[a-z-]+|"
            r"fixtures-[a-z-]+|enrollment-[a-z-]+)",
            operation,
        ) is not None, "prepare-operation-code")
        self.value["operation"] = operation
        if operation.startswith("migration-"):
            self.value["migration"] = operation.removeprefix("migration-").replace("-", "_")
        else:
            self.value["migration"] = None
        frame = inspect.currentframe().f_back
        try:
            self.value["operationSource"] = repository_location([(frame.f_code.co_filename, frame.f_lineno)])
        finally:
            del frame
        self.save()

    def checkpoint(self, name):
        require(name in {
            "resources-bound", "target-attested", "schema-committed", "schema-verified",
            "fixtures-committed", "enrollment-committed", "artifacts-published",
        }, "prepare-checkpoint-code")
        require(len(self.value["checkpoints"]) < 8, "prepare-checkpoint-bound")
        self.value["checkpoints"].append(name)
        self.save()

    def failure(self, error):
        self.value["postgresqlDiagnostic"] = sanitized_postgresql_diagnostic(error)
        self.value.update(
            status="failed", exceptionCategory=type(error).__name__,
            sqlstate=safe_sqlstate(error),
            source=repository_location([
                (frame.filename, frame.lineno)
                for frame in traceback.extract_tb(error.__traceback__)
            ]),
        )
        self.save()

    def backend(self, connection, phase):
        """Call after SET TRANSACTION isolation and before protected effects."""
        require(phase in {"schema", "fixtures", "enrollment"}, "prepare-backend-phase")
        row = connection.exec_driver_sql(
            "SELECT pg_backend_pid(),clock_timestamp(),backend_start "
            "FROM pg_catalog.pg_stat_activity WHERE pid=pg_backend_pid()"
        ).one()
        self.value.setdefault("backendCorrelation", {})[phase] = {
            "backendPid": row[0], "observedAt": row[1].isoformat(),
            "backendStartedAt": row[2].isoformat() if row[2] is not None else None,
        }
        self.save()

    @contextmanager
    def transaction(self, engine, phase):
        require(phase in {"schema", "fixtures", "enrollment"}, "prepare-transaction-phase")
        states = self.value["transactions"]
        states[phase] = "not-started"
        self.operation(phase + "-transaction-begin")
        connection = engine.connect()
        try:
            transaction = connection.begin()
            states[phase] = "active"
            self.save()
            try:
                yield connection
            except BaseException:
                try:
                    transaction.rollback()
                except BaseException as rollback_error:
                    states[phase] = "rollback-indeterminate"
                    self.value["rollbackFailureCategory"] = type(rollback_error).__name__
                else:
                    states[phase] = "rolled-back"
                try:
                    self.save()
                except Exception:
                    # Preserve the primary SQL failure even if evidence storage fails.
                    print("Preparation rollback diagnostic persistence failed.", file=sys.stderr)
                raise
            else:
                self.operation(phase + "-commit")
                states[phase] = "commit-indeterminate"
                self.save()
                # A commit failure is never reported as a successful rollback.
                transaction.commit()
                states[phase] = "committed"
                self.save()
        finally:
            primary_active = sys.exc_info()[0] is not None
            try:
                connection.close()
            except BaseException as close_error:
                self.value["connectionCloseFailureCategory"] = type(close_error).__name__
                try:
                    self.save()
                except Exception:
                    print("Preparation close diagnostic persistence failed.", file=sys.stderr)
                if not primary_active:
                    raise


@contextmanager
def audit_reader(attestation, credentials):
    verifier = IsolatedTargetVerifier(attestation)
    engine = _engine(URL.create(
        "postgresql+psycopg", username="eaag_s03_identity",
        password=read_secret(Path(credentials) / "eaag_s03_identity"),
        host="127.0.0.1", port=attestation["port"], database=attestation["database"],
    ))
    try:
        verifier.require_endpoint(engine.url)
        with engine.connect().execution_options(isolation_level="READ COMMITTED") as connection:
            try:
                connection.exec_driver_sql("SET TRANSACTION READ ONLY")
                verifier.verify_on(connection)
                yield connection
            finally:
                connection.rollback()
    finally:
        engine.dispose()


def audit_executor(owner_connection, identity_connection):
    """Capacity metadata uses owner; closed history SQL uses authenticated Identity."""
    def execute(statement, parameters):
        sql = str(statement)
        if sql in HISTORY_SQL:
            return identity_connection.execute(
                text(statement) if isinstance(statement, str) else statement, parameters,
            )
        require(isinstance(statement, str), "audit-executor-statement-contract")
        return owner_connection.execute(text(statement), parameters)
    return execute


def sanitized_postgresql_diagnostic(error):
    """Keep structural driver diagnostics, never SQL, arguments or message text."""
    from iam_p01_h08_permission_inspect import safe_object_identifier, LOG_FUNCTIONS
    diag = getattr(getattr(error, "orig", error), "diag", None)
    allowed = LOG_FUNCTIONS | {
        "audit.iam_p01_touch_integrity_fence", "audit.iam_p01_integrity_block_fence",
        "audit.iam_p01_integrity_status_serializable",
    }
    primary = getattr(diag, "message_primary", "") or ""
    denied = re.match(
        r'permission denied for (schema|table|relation|sequence|function) '
        r'(?:"([A-Za-z_][A-Za-z_0-9.]*)"|([A-Za-z_][A-Za-z_0-9.]*))', primary,
    )
    denied_object = safe_object_identifier(denied[1], denied[2] or denied[3]) if denied else None
    if denied:
        kind, name = denied[1], denied[2] or denied[3]
        extra = allowed if kind == "function" else (
            {"audit.iam_p01_integrity_fences"} if kind in {"table", "relation"} else set()
        )
        if name in extra:
            denied_object = {"kind": kind, "identifier": name}
        elif matches := sorted(item for item in extra if item.rsplit(".", 1)[-1] == name):
            denied_object = {"kind": kind, "unqualifiedIdentifier": name,
                             "sourceCandidates": matches, "schemaResolved": False}
    contexts = []
    for line in (getattr(diag, "context", "") or "").splitlines():
        match = re.fullmatch(
            r'\s*PL/pgSQL function ([A-Za-z_][A-Za-z_0-9.]*)(?:\([^)\n]*\))? '
            r'line ([0-9]{1,6}) at (SQL statement|RAISE|PERFORM|RETURN QUERY|assignment)\s*', line,
        )
        if match:
            names = [name for name in allowed if name == match[1]
                     or name.rsplit(".", 1)[-1] == match[1]]
            if len(names) == 1 and len(contexts) < 16:
                contexts.append({"function": names[0], "functionLine": int(match[2]),
                                 "operation": match[3]})
    return {
        "sqlstate": safe_sqlstate(error),
        "deniedObject": denied_object,
        "functionContext": contexts, "rawExceptionExcluded": True,
        "sqlAndParameterValuesExcluded": True,
    }


def verify_cleanup_catalog(value, cluster, marker, schemas, installation_rows):
    """Observed catalog proof, never schemaInstalled/fixture-file assumptions."""
    require(cluster == str(value["clusterId"]), "cleanup-cluster-changed")
    if marker is None:
        require(not schemas and installation_rows is None, "cleanup-unmarked-dirty-target")
    else:
        require(marker == value["marker"], "cleanup-marker-mismatch")
        require(installation_rows == [(value["runId"], cluster)],
                "cleanup-installation-mismatch")

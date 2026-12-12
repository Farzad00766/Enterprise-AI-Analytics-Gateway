"""Independent, owner-authorized read-only diagnostics of unchanged Candidate04 verification."""

import argparse
import hashlib
import inspect
import json
import os
import re
import sys
from contextlib import contextmanager
from pathlib import Path

from audit_lease_evidence import decode_json, publish_json, reserve

ROOT = Path(__file__).resolve().parents[1]
SOURCE_SHA = "510f17416de93bbaf236ebb3908661ed244a88cbfa24a47a48783f8a4bfab581"
MANIFEST_SHA = "91a50e16001eb48ffeb1d965543cd1da3946b737b1777ab1d8c09eab9b8a4f87"
REVIEW_SHA = "b5b37e6e93f33cf96f938cce9e8f715e0c7d25253a9cf188befd0d19d6256c79"
BOUNDARIES = (
    "reviewed-evidence",
    "configuration",
    "connected-identity",
    "system-identifier",
    "migration-revision",
    "catalog-projection",
    "functions-capabilities",
    "column-privileges-rls",
    "constraints",
    "capture-completeness",
    "publication",
)
# Only literal invariant messages from the reviewed verification path may leave this process.
INVARIANTS = frozenset(
    """
candidate04-binding-drift owner-review-drift
policy-credentials-must-be-outside-review-workspace
unapproved-policy-target-config policy-target-address-or-role-mismatch
canonical-configuration-is-forbidden unexpected-policy-target-config-fields
isolated-policy-target-identity-mismatch isolated-policy-container-verification-failed
unexpected-policy-container-identifier unapproved-policy-container
unapproved-policy-cluster-identifier isolated-policy-admin-target-mismatch
unexpected-attribution-revision reviewed-acl-entry-missing-or-duplicate
unexpected-v2-function-set unexpected-attribution-column-acl
unexpected-workspace-rls-predicate unapproved-catalog-delta
unapproved-function-definition-delta unexpected-v2-function-body-or-identity
unexpected-v2-function-grant unexpected-v2-effective-function-grant
nested-capability-execute-unavailable unexpected-v2-column-type-or-nullability
unexpected-direct-runtime-access unexpected-reviewed-attribution-constraint-set
unexpected-live-attribution-constraint-set unexpected-attribution-constraint-definition
unrecognized-attribution-expression-token unexpected-attribution-expression-token
trailing-attribution-expression-token unsupported-attribution-expression-operand
unsupported-attribution-expression-cast unsupported-attribution-expression-array
unsupported-attribution-expression-list historical-row-bound-exceeded
legacy-audit-actor-column-populated attribution-row-bound-exceeded
""".split()
) | {"Snapshot capacity exceeded"}
SQLSTATES = frozenset(
    {
        "42501",
        "42P01",
        "42703",
        "42883",
        "57014",
        "55P03",
        "25006",
        "08001",
        "08006",
        "28P01",
        "3D000",
    }
)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def canonical(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    ).hexdigest()


@contextmanager
def read_only_connections():
    # libpq applies these settings before any existing engine's identity probe runs.
    previous = os.environ.get("PGOPTIONS")
    os.environ["PGOPTIONS"] = (
        "-c default_transaction_read_only=on -c statement_timeout=5000 -c lock_timeout=5000"
    )
    try:
        yield
    finally:
        if previous is None:
            os.environ.pop("PGOPTIONS", None)
        else:
            os.environ["PGOPTIONS"] = previous


def validate_sources():
    manifest_path = ROOT / "docs/slice-07-2-6-source-review-manifest.json"
    if sha(manifest_path) != MANIFEST_SHA:
        raise ValueError("candidate04-binding-drift")
    manifest = decode_json(manifest_path.read_bytes())
    if canonical(manifest["sources"]) != SOURCE_SHA:
        raise ValueError("candidate04-binding-drift")
    for name, fingerprint in manifest["reviewPackageFiles"].items():
        if sha(ROOT / name) != fingerprint:
            raise ValueError("candidate04-binding-drift")
    review_path = ROOT / "docs/slice-07-2-6-review-v726-review02.json"
    if sha(review_path) != REVIEW_SHA:
        raise ValueError("owner-review-drift")
    review = decode_json(review_path.read_bytes())
    if review["passed"] is not True or review["sources"] != manifest["sources"]:
        raise ValueError("owner-review-drift")


class Evidence:
    def __init__(self):
        self.current = BOUNDARIES[0]
        self.exception_boundary = None
        self.report = {
            "schemaVersion": "s0726-target-diagnostic/v1",
            "reviewedCandidate04SourceSha256": SOURCE_SHA,
            "diagnosticWrapperSha256": sha(Path(__file__)),
            "completedBoundaries": [],
            "firstFailedBoundary": None,
            "invariantCode": None,
            "exceptionCategory": None,
            "sqlstate": None,
            "readOnlyExecutionStatus": "not-started",
            "targetIdentityVerified": False,
            "systemIdentifierVerified": False,
            "catalogSectionMismatches": [],
            "exitCode": 1,
        }

    def complete(self, boundary):
        if boundary not in self.report["completedBoundaries"]:
            self.report["completedBoundaries"].append(boundary)

    def step(self, boundary, operation):
        self.current = boundary
        result = operation()
        self.complete(boundary)
        return result

    def failure(self, error):
        if self.report["readOnlyExecutionStatus"] != "not-started":
            self.report["readOnlyExecutionStatus"] = "read-only-failed"
        self.report["firstFailedBoundary"] = (
            self.exception_boundary[1]
            if self.exception_boundary and self.exception_boundary[0] is error
            else self.current
        )
        if self.report["firstFailedBoundary"] == BOUNDARIES[2]:
            self.report["targetIdentityVerified"] = False
        if self.report["firstFailedBoundary"] == BOUNDARIES[3]:
            self.report["systemIdentifierVerified"] = False
        message = error.args[0] if error.args and type(error.args[0]) is str else None
        self.report["invariantCode"] = message if message in INVARIANTS else "unclassified"
        category = "unclassified"
        if isinstance(error, ValueError):
            category = "validation-error"
        elif isinstance(error, OSError):
            category = "filesystem-error"
        else:
            from sqlalchemy.exc import SQLAlchemyError

            if isinstance(error, SQLAlchemyError):
                category = "database-error"
        self.report["exceptionCategory"] = category
        seen = set()
        current = error
        for _ in range(4):
            if current is None or id(current) in seen:
                break
            seen.add(id(current))
            code = getattr(current, "sqlstate", None)
            if type(code) is str and code in SQLSTATES:
                self.report["sqlstate"] = code
                break
            current = (
                getattr(current, "orig", None)
                or getattr(current, "__cause__", None)
                or getattr(current, "__context__", None)
            )


def compare_system_identifier(target, admin_file):
    # Do not call admin_engine(): its container probe is not explicitly READ ONLY.
    import run_slice0726_target as owner
    from sqlalchemy import create_engine, text
    from sqlalchemy.engine import URL

    container = owner.docker("compose", "-f", str(owner.COMPOSE), "ps", "-q", "postgres")
    if not re.fullmatch(r"[a-f0-9]{12,64}", container):
        raise ValueError("unexpected-policy-container-identifier")
    owner.container_identity(json.loads(owner.docker("inspect", container))[0])
    cluster = owner.docker(
        "exec",
        container,
        "psql",
        "-X",
        "-qAt",
        "-v",
        "ON_ERROR_STOP=1",
        "-U",
        owner.ADMIN,
        "-d",
        owner.DATABASE,
        "-c",
        "BEGIN READ ONLY; SELECT system_identifier FROM pg_control_system(); COMMIT;",
    )
    if not re.fullmatch(r"[0-9]{10,24}", cluster):
        raise ValueError("unapproved-policy-cluster-identifier")
    password = owner.private_path(admin_file).read_text(encoding="utf-8").strip()
    engine = create_engine(
        URL.create(
            "postgresql+psycopg",
            username=owner.ADMIN,
            password=password,
            host="127.0.0.1",
            port=owner.PORT,
            database=owner.DATABASE,
        ),
        hide_parameters=True,
        echo=False,
        connect_args={"connect_timeout": 5},
    )
    try:
        with engine.connect() as connection:
            connection.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"))
            connection.execute(text("SET LOCAL statement_timeout='5s'"))
            owner.check_admin(connection, cluster)
            # Bind the independently compared connection to the configured target marker too.
            found = connection.execute(
                text(
                    "SELECT EXISTS(SELECT 1 FROM pg_roles WHERE rolname=:marker "
                    "AND NOT rolcanlogin)"
                ),
                {"marker": "s0726_target_" + target.target_id},
            ).scalar_one()
            if found is not True:
                raise ValueError("isolated-policy-target-identity-mismatch")
    finally:
        engine.dispose()


def capture_with_boundaries(target, evidence):
    """Observe actual Candidate04 calls, without replacing any verifier or predicate."""
    import slice072_catalog as catalog
    import slice0726_target as targets

    starts = {
        targets.PolicyTarget.engine.__code__: BOUNDARIES[2],
        catalog.revision.__code__: BOUNDARIES[4],
        catalog.security_projection.__code__: BOUNDARIES[5],
        catalog.verify_delta.__code__: BOUNDARIES[5],
        catalog.verify_functions.__code__: BOUNDARIES[6],
        catalog.verify_constraints.__code__: BOUNDARIES[8],
        catalog.snapshot.__code__: BOUNDARIES[9],
        catalog.compatible_rows.__code__: BOUNDARIES[9],
    }
    finishes = {
        catalog.revision.__code__: BOUNDARIES[4],
        catalog.verify_delta.__code__: BOUNDARIES[5],
        catalog.verify_functions.__code__: BOUNDARIES[6],
        catalog.verify_constraints.__code__: BOUNDARIES[8],
        catalog.verify_attribution_security.__code__: BOUNDARIES[7],
        catalog.capture.__code__: BOUNDARIES[9],
    }
    lines, first = inspect.getsourcelines(catalog.verify_attribution_security)
    privilege_line = first + next(
        i for i, line in enumerate(lines) if "for login in LOGINS.values():" in line
    )
    failed_frames = set()

    def trace(frame, event, arg):
        code = frame.f_code
        if event == "call" and code in starts:
            evidence.current = starts[code]
        elif event == "line" and code is catalog.verify_attribution_security.__code__:
            if frame.f_lineno == privilege_line:
                evidence.current = BOUNDARIES[7]
        elif event == "exception" and (code in starts or code in finishes):
            error = arg[1]
            failed_frames.add(id(frame))
            if evidence.exception_boundary is None:
                boundary = evidence.current
                if error.args and error.args[0] == "unexpected-v2-column-type-or-nullability":
                    boundary = BOUNDARIES[7]
                evidence.exception_boundary = (error, boundary)
                if code is catalog.verify_delta.__code__:
                    actual = frame.f_locals.get("projection")
                    expected = frame.f_locals.get("expected", {}).get("projection")
                    if type(actual) is dict and type(expected) is dict:
                        evidence.report["catalogSectionMismatches"] = [
                            {
                                "section": name,
                                "expectedSha256": canonical(expected.get(name)),
                                "actualSha256": canonical(actual.get(name)),
                            }
                            for name in sorted(set(actual) | set(expected))
                            if name
                            in {
                                "roles",
                                "memberships",
                                "schemas",
                                "relations",
                                "columns",
                                "functions",
                                "policies",
                            }
                            and actual.get(name) != expected.get(name)
                        ]
        elif event == "return" and code in finishes and id(frame) not in failed_frames:
            evidence.complete(finishes[code])
        elif event == "return" and code is targets.PolicyTarget.engine.__code__:
            evidence.current = BOUNDARIES[9]
        return trace

    previous = sys.gettrace()
    try:
        sys.settrace(trace)
        targets.read_policy(target)  # Existing READ ONLY transaction and complete capture.
    finally:
        sys.settrace(previous)


def run(args, evidence):
    evidence.step(BOUNDARIES[0], validate_sources)
    # Import verified code only after checking its Candidate04 fingerprints.
    import run_slice0726_target as owner
    import slice0726_target as targets

    def configuration():
        owner.private_path(args.admin_file)
        return targets.load_target(owner.private_path(args.config))

    target = evidence.step(BOUNDARIES[1], configuration)

    def identity():
        engine = target.engine("migrator")  # Existing marker/version/session identity checks.
        engine.dispose()

    evidence.report["readOnlyExecutionStatus"] = "read-only-started"
    with read_only_connections():
        evidence.step(BOUNDARIES[2], identity)
        evidence.report["targetIdentityVerified"] = True
        evidence.step(BOUNDARIES[3], lambda: compare_system_identifier(target, args.admin_file))
        evidence.report["systemIdentifierVerified"] = True
        capture_with_boundaries(target, evidence)
    evidence.report["readOnlyExecutionStatus"] = "read-only-completed"
    evidence.report["exitCode"] = 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True)
    parser.add_argument("--admin-file", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--authorize-owner", action="store_true")
    parser.add_argument("--authorize-read-only", action="store_true")
    args = parser.parse_args(argv)
    if not args.authorize_owner or not args.authorize_read_only:
        parser.error("explicit owner and read-only authorization required")
    evidence = Evidence()
    try:
        with reserve(args.output):
            try:
                run(args, evidence)
            except Exception as error:
                evidence.failure(error)
            evidence.current = BOUNDARIES[10]
            evidence.complete(BOUNDARIES[10])
            # The publication entry is provisional until this exclusive atomic write succeeds.
            publish_json(args.output, evidence.report)
    except Exception:
        print("Diagnostic destination unavailable; no evidence overwritten.", file=sys.stderr)
        return 1
    return evidence.report["exitCode"]


if __name__ == "__main__":
    sys.exit(main())

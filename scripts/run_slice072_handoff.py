"""Owner-operated Slice 07.2.2 handoff. No database access on import or --help."""

import argparse
import os
import sys
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

from audit_lease_evidence import decode_json, publish_bytes, publish_json, reserve
from run_slice07_offline import suites
from run_slice071_handoff import LEGACY_EMPTY_TABLES, PRESERVATION_EXCEPTION, TAG, check_subset
from run_slice0721_offline import (
    OFFLINE_DIRS,
    PG_DIRS,
    ROOT,
    benchmark_output,
    digest,
    run_population,
)
from run_slice0722_offline import verify_inputs
from slice072_catalog import AFTER, BEFORE, MEMBERS, MIGRATOR, capture, prior

STAGES = (
    "review",
    "preflight",
    "verify-before",
    "migrate",
    "verify",
    "ledger-noop",
    "attribution",
    "secret",
    "audit-policy",
    "postgresql",
    "combined",
    "capture",
    "ledger-final",
    "verify-after",
    "preservation",
    "closeout",
)
REVIEW = {"review", "closeout"}
READ = {"preflight", "verify-before", "verify", "capture", "verify-after", "preservation"}
MIGRATION = {"migrate", "ledger-noop", "ledger-final"}
FIXTURES = {"attribution", "secret", "audit-policy", "postgresql", "combined"}
LEGACY = {"postgresql", "combined"}
AUDIT_POLICY_OPT_INS = ("0521", "06", "063", "064", "064_BARRIER", "072")
REGRESSION_OPT_INS = ("02", "03", "04", "041", "051", "071", *AUDIT_POLICY_OPT_INS)
STAGE_OPT_INS = {
    "attribution": ("072",),
    "secret": ("072",),
    "audit-policy": AUDIT_POLICY_OPT_INS,
    "postgresql": REGRESSION_OPT_INS,
    "combined": REGRESSION_OPT_INS,
}
CAPTURE_KEYS = ("state", "rowCommitments", "compatibleSnapshot", "v2AuditCommitments")

# Recovery acceptance bridge: a distinct evidence type and namespace that substitutes for the
# frozen failed Attribution stage in the recovery continuation. A raw recovery attempt can
# never serve as a Stage 08 predecessor.
ACCEPTANCE_NAMESPACE = "docs/slice-07-2-5-live-{tag}.json"
CONTINUATION_BINDINGS = (
    "offlineIds",
    "postgresqlIds",
    "offlineEvidence",
    "preflightTag",
    "verifiedTag",
    "originalSources",
)


def authorize(args):
    flags = (
        args.authorize_review,
        args.authorize_read_only,
        args.authorize_migration,
        args.authorize_fixtures,
        args.authorize_legacy_fixture_rebuild,
    )
    if flags != (
        args.stage in REVIEW,
        args.stage in READ | FIXTURES,
        args.stage in MIGRATION,
        args.stage in FIXTURES,
        args.stage in LEGACY,
    ):
        raise ValueError("unexpected-stage-authorization")
    recovery_acceptance = getattr(args, "recovery_acceptance", None)
    audit_acceptance = getattr(args, "audit_acceptance", None)
    if audit_acceptance is not None and (args.stage != "postgresql" or args.previous is not None):
        raise ValueError("audit-acceptance-only-for-postgresql-stage")
    pg_acceptance = getattr(args, "postgresql_acceptance", None)
    if pg_acceptance is not None and (
        args.stage != "combined"
        or args.previous is not None
        or audit_acceptance is not None
        or recovery_acceptance is not None
    ):
        raise ValueError("postgresql-acceptance-only-for-combined")
    if recovery_acceptance is not None and (args.stage != "secret" or args.previous is not None):
        raise ValueError("recovery-acceptance-only-for-secret-stage")
    needs_predecessor = (
        args.stage != "review"
        and recovery_acceptance is None
        and audit_acceptance is None
        and pg_acceptance is None
    )
    if needs_predecessor != (args.previous is not None):
        raise ValueError("unexpected-stage-predecessor")
    if args.stage != "review" and any((args.offline_tag, args.quality_tag, args.foundation_tag)):
        raise ValueError("only-review-selects-offline-evidence")


def offline_review(args, sources, *, slice_name="07-2-2"):
    checked = {}
    for stage, tag in (
        ("offline", args.offline_tag),
        ("quality", args.quality_tag),
        ("foundation", args.foundation_tag),
    ):
        if tag is None or TAG.fullmatch(tag) is None:
            raise ValueError("missing-reviewed-validation-tag")
        path = ROOT / f"docs/slice-{slice_name}-{stage}-{tag}.json"
        data = decode_json(path.read_bytes())
        if (
            data["sources"] != sources
            or data["stage"] != stage
            or data["tag"] != tag
            or data["passed"] is not True
            or data["exitCode"] != 0
            or data["postgresqlTestsExecuted"] is not False
            or data["migrationExecuted"] is not False
            or data["productionExecuted"] is not False
        ):
            raise ValueError("unreviewed-offline-result")
        if stage in {"offline", "foundation"} and not data.get("companionSha256"):
            raise ValueError("required-validation-companion-missing")
        if (
            "companionSha256" in data
            and digest(path.with_name(path.stem + "-companion.json")) != data["companionSha256"]
        ):
            raise ValueError("validation-companion-fingerprint-mismatch")
        checked[stage] = {"tag": tag, "sha256": digest(path)}
        if stage == "offline":
            populations = {key: data[key] for key in ("offlineIds", "postgresqlIds")}
    return {"offlineEvidence": checked, **populations}


def rebind_offline(evidence, sources, *, slice_name="07-2-2"):
    tags = {
        f"{stage}_tag": evidence[stage]["tag"]
        for stage in (
            "offline",
            "quality",
            "foundation",
        )
    }
    reviewed = offline_review(argparse.Namespace(**tags), sources, slice_name=slice_name)
    if reviewed["offlineEvidence"] != evidence:
        raise ValueError("reviewed-offline-evidence-drift")
    return reviewed


def recovery_acceptance(tag, sources):
    """Validate the recovery acceptance record as the Stage 08 (secret) predecessor.

    The acceptance record is a distinct evidence type in a distinct namespace that proves the
    successful candidate11 Attribution recovery. It is the only recovery-continuation
    predecessor; a raw `attribution-attempt` record can never satisfy this check.
    """
    from run_slice0725_acceptance import validate_consumption

    if tag is None or TAG.fullmatch(tag) is None:
        raise ValueError("explicit-recovery-acceptance-required")
    path = ROOT / ACCEPTANCE_NAMESPACE.format(tag=tag)
    data = decode_json(path.read_bytes())
    validate_consumption(tag, data, sources)
    return path, data


def predecessor(tag, expected, sources, *, historical_attribution=None):
    if tag is None or TAG.fullmatch(tag) is None:
        raise ValueError("invalid-predecessor-tag")
    path = ROOT / f"docs/slice-07-2-2-live-{tag}.json"
    data = decode_json(path.read_bytes())
    if (
        data["passed"] is not True
        or data["exitCode"] != 0
        or data["tag"] != tag
        or data["stage"] != expected
        or data["sources"] != sources
    ):
        raise ValueError("unreviewed-predecessor")
    companion_hash = data.get("companionSha256")
    if companion_hash and digest(path.with_name(path.stem + "-companion.json")) != companion_hash:
        raise ValueError("predecessor-companion-fingerprint-mismatch")
    if expected != "review":
        prior_link = data["predecessor"]
        before = STAGES[STAGES.index(expected) - 1]
        if "recoveryAcceptance" in prior_link:
            if expected != "secret" or prior_link["recoveryAcceptance"] is not True:
                raise ValueError("unexpected-recovery-predecessor-link")
            verifier = historical_attribution or recovery_acceptance
            old_path, parent = verifier(prior_link["tag"], sources)
        elif "auditAcceptance" in prior_link:
            if expected != "postgresql" or prior_link["auditAcceptance"] is not True:
                raise ValueError("unexpected-audit-acceptance-link")
            from run_slice0726_recovery import accepted_audit

            old_path, parent = accepted_audit(prior_link["tag"], sources)
        elif "postgresqlAcceptance" in prior_link:
            if expected != "combined" or prior_link["postgresqlAcceptance"] is not True:
                raise ValueError("unexpected-stage10-acceptance-link")
            from run_slice0727_recovery import accepted_postgresql

            old_path, parent = accepted_postgresql(prior_link["tag"], sources)
        else:
            old_path, parent = predecessor(
                prior_link["tag"], before, sources, historical_attribution=historical_attribution
            )
        if digest(old_path) != prior_link["sha256"]:
            raise ValueError("predecessor-fingerprint-mismatch")
        if "originalSources" in parent and any(
            data.get(key) != parent[key] for key in CONTINUATION_BINDINGS
        ):
            raise ValueError("recovery-continuation-binding-drift")
        if expected in LEGACY and "isolatedIdentity" in parent:
            from slice0726_execution import verify_regression

            verify_regression(expected, data, parent)
    else:
        # Rebind the actual offline reports and companions before accepting any live chain.
        reviewed = rebind_offline(data["offlineEvidence"], sources)
        if any(data[key] != value for key, value in reviewed.items()):
            raise ValueError("reviewed-offline-evidence-drift")
    return path, data


def database():
    from audit_validation import load_config
    from eaag_persistence.configuration import MARKER, TestDatabase, verify_target

    data = load_config()
    target = TestDatabase(data["migrator"], MARKER)
    if target.parsed().port != 55432 or target.parsed().username != MIGRATOR:
        raise ValueError("unexpected-disposable-database-target")
    engine = target.engine()
    try:
        verify_target(engine, MIGRATOR)
    except Exception:
        engine.dispose()
        raise
    return target, engine


def read_database(expected):
    from run_slice064_migration import local_settings
    from sqlalchemy import text

    _, engine = database()
    try:
        with engine.connect() as connection:
            connection.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"))
            local_settings(connection)
            if int(connection.execute(text("SHOW server_version_num")).scalar_one()) // 10000 != 17:
                raise ValueError("unexpected-postgresql-major")
            return capture(connection, expected)
    finally:
        engine.dispose()


def upgrade(connection):
    from alembic import command
    from alembic.config import Config

    config = Config(str(ROOT / "infrastructure/database/migrations/alembic.ini"))
    config.attributes.update(connection=connection, audit_attribution_validation="slice072-v1")
    command.upgrade(config, AFTER)


def migration(expected, result):
    from audit_lease_validation import security_projection
    from audit_validation import STATE, revision, snapshot
    from run_slice064_migration import local_settings, verify_admin
    from sqlalchemy import create_engine, text

    if read_database(BEFORE) != expected:
        raise ValueError("migration-predecessor-drift")
    target, engine = database()
    admin = None
    attempted = False
    try:
        admin = create_engine(
            target.parsed().set(
                username="eaag_s02_admin", password=(STATE / "admin-password").read_text().strip()
            ),
            hide_parameters=True,
            echo=False,
            connect_args={"connect_timeout": 5},
        )
        membership = text(
            "SELECT count(*) FROM pg_auth_members m JOIN pg_roles a ON a.oid=m.roleid "
            "JOIN pg_roles b ON b.oid=m.member WHERE a.rolname=ANY(:roles) AND b.rolname=:member"
        )
        values = {"roles": list(MEMBERS), "member": MIGRATOR}
        with admin.begin() as connection:
            local_settings(connection)
            verify_admin(connection)
            if connection.execute(membership, values).scalar_one() != 0:
                raise ValueError("unexpected-preexisting-migration-role-membership")
            attempted = True
            result["temporaryMembershipCleanupRequired"] = True
            for role in MEMBERS:
                connection.execute(text(f"GRANT {role} TO {MIGRATOR} WITH INHERIT FALSE"))
        with engine.begin() as connection:
            local_settings(connection)
            current = security_projection(connection)
            roles = [[role, MIGRATOR, False, False, True] for role in MEMBERS]
            for grant in roles:
                current["projection"]["memberships"].remove(grant)
            before = expected["state"]
            sequence = connection.execute(
                text("SELECT last_value,is_called FROM audit.audit_sequence")
            ).one()
            if (
                revision(connection) != BEFORE
                or snapshot(connection) != before["snapshot"]
                or list(sequence) != before["sequence"]
                or current["projection"] != before["security"]["projection"]
                or current["functionDefinitionSha256"]
                != before["security"]["functionDefinitionSha256"]
            ):
                raise ValueError("migration-state-drift-after-temporary-grants")
            result["migrationCommit"] = "unconfirmed"
            result["migrationExecuted"] = None
            upgrade(connection)
            provisional = capture(connection, AFTER, temporary=True)
            require_preserved(expected, provisional, unchanged=True)
        result["migrationCommit"] = "confirmed"
        result["migrationExecuted"] = True
    finally:
        try:
            if attempted and admin is not None:
                with admin.begin() as connection:
                    local_settings(connection)
                    verify_admin(connection)
                    for role in MEMBERS:
                        connection.execute(text(f"REVOKE {role} FROM {MIGRATOR}"))
                    if connection.execute(membership, values).scalar_one() != 0:
                        raise ValueError("migration-role-cleanup-unconfirmed")
                result["temporaryMembershipCleanupRequired"] = False
        finally:
            if admin is not None:
                admin.dispose()
            engine.dispose()
    after = read_database(AFTER)
    require_preserved(expected, after, unchanged=True)
    result["observedCatalogDelta"] = {
        "before": expected["state"]["security"]["boundarySha256"],
        "after": after["state"]["security"]["boundarySha256"],
    }
    return after


def require_preserved(before, after, *, unchanged):
    if unchanged:
        if (
            before["rowCommitments"] != after["rowCommitments"]
            or before["v2AuditCommitments"] != after["v2AuditCommitments"]
            or before["compatibleSnapshot"] != after["compatibleSnapshot"]
            or before["state"]["sequence"] != after["state"]["sequence"]
        ):
            raise ValueError("in-place-migration-row-or-sequence-change")
        return None
    return preservation(before, after, legacy_rebuild=True)


def ledger(expected):
    from audit_validation import revision
    from run_slice064_migration import local_settings

    _, engine = database()
    try:
        with engine.begin() as connection:
            local_settings(connection)
            if revision(connection) != AFTER or capture(connection, AFTER) != expected:
                raise ValueError("no-op-precondition-drift")
            upgrade(connection)
            if capture(connection, AFTER) != expected:
                raise ValueError("ledger-noop-changed-state")
    finally:
        engine.dispose()
    if read_database(AFTER) != expected:
        raise ValueError("no-op-independent-readback-mismatch")
    return expected


def fixture_variable(name):
    return (name.startswith("EAAG_SLICE") and name.endswith("_RUN_POSTGRESQL")) or name in {
        "EAAG_AUDIT_FIXTURES_AUTHORIZED",
        "EAAG_SLICE02_RUN_ID",
    }


@contextmanager
def fixture_environment(stage):
    flags = STAGE_OPT_INS[stage]
    original = {key: os.environ.pop(key) for key in list(os.environ) if fixture_variable(key)}
    try:
        os.environ.update({f"EAAG_SLICE{flag}_RUN_POSTGRESQL": "1" for flag in flags})
        os.environ["EAAG_AUDIT_FIXTURES_AUTHORIZED"] = "1"
        yield
    finally:
        for key in list(os.environ):
            if fixture_variable(key):
                del os.environ[key]
        os.environ.update(original)


def discover_fixture_tests(stage, reviewed):
    if stage in {"attribution", "secret"}:

        def selected(test_id):
            return test_id.startswith("test_secret_attribution_postgresql.") and (
                ".test_broker_" in test_id
            ) == (stage == "secret")

        tests = [test for test in suites(["integration/secrets"]) if selected(test.id())]
        ids = {i for i in reviewed["postgresqlIds"] if selected(i)}
    elif stage == "audit-policy":
        tests = suites(
            ["policy", "integration/audit", "integration/audit_lease", "integration/policy"]
        )
        tests.extend(
            test
            for test in suites(["architecture"])
            if test.id().startswith("test_policy_boundaries.")
        )
        ids = {
            i
            for i in reviewed["offlineIds"] + reviewed["postgresqlIds"]
            if i.startswith(
                (
                    "test_policy_",
                    "test_audit_postgresql.",
                    "test_audit_lease_postgresql.",
                    "test_audit_integrity_postgresql.",
                )
            )
        }
    elif stage in LEGACY:
        tests = suites(PG_DIRS + (OFFLINE_DIRS if stage == "combined" else []))
        ids = set(reviewed["postgresqlIds"])
        if stage == "combined":
            ids.update(reviewed["offlineIds"])
    else:
        raise ValueError("fixture-discovery-stage-required")
    if not ids or {test.id() for test in tests} != ids or len(tests) != len(ids):
        raise ValueError("unexpected-live-test-identifiers")
    return tests


def allocate_fixture_namespace():
    # Called only by the two explicitly authorized legacy rebuild stages.
    from audit_validation import STATE

    counter = STATE / "run-counter"
    number = int(counter.read_text()) + 1
    with TemporaryDirectory(prefix=".slice0722-counter-", dir=STATE) as folder:
        staged = Path(folder) / "counter.tmp"
        staged.write_text(str(number))
        os.replace(staged, counter)
    os.environ["EAAG_SLICE02_RUN_ID"] = str(number)


def execute_tests(stage, reviewed, scratch, companion, evidence, *, diagnostics=None):
    with fixture_environment(stage), benchmark_output(scratch) as benchmark:
        tests = discover_fixture_tests(stage, reviewed)
        evidence["discoveredTestIds"] = sorted(test.id() for test in tests)
        skipped = [
            test.id()
            for test in tests
            if getattr(type(test), "__unittest_skip__", False)
            or getattr(getattr(test, test._testMethodName), "__unittest_skip__", False)
        ]
        if skipped:
            evidence["discoverySkips"] = sorted(skipped)
            raise ValueError("unapproved-discovery-skip")
        if stage in LEGACY:
            allocate_fixture_namespace()
        evidence.update(testRunStarted=True, testRunCompleted=False, postgresqlTestsExecuted=None)
        try:
            result = (
                run_population(tests)
                if diagnostics is None
                else run_population(tests, race_diagnostics=diagnostics)
            )
            pg_outcomes = set(reviewed["postgresqlIds"]) & result["outcomes"].keys()
            pg_cases = sum(result["outcomes"][name] != "skipped" for name in pg_outcomes)
            evidence.update(
                testResult=result,
                testRunCompleted=True,
                postgresqlTestsExecuted=pg_cases > 0,
                postgresqlReportedCases=pg_cases,
            )
        finally:
            if benchmark.is_file():
                publish_bytes(companion, benchmark.read_bytes())


def preservation(before, after, *, legacy_rebuild):
    if tuple(after["state"]["sequence"]) < tuple(before["state"]["sequence"]):
        raise ValueError("audit-sequence-rewound")
    tables = check_subset(
        before["rowCommitments"],
        after["rowCommitments"],
        allow_reviewed_fixture_rebuild=legacy_rebuild,
    )
    v2 = check_subset(
        {"audit.events:v1alpha2": before["v2AuditCommitments"]},
        {"audit.events:v1alpha2": after["v2AuditCommitments"]},
        allow_reviewed_fixture_rebuild=False,
    )
    return tables | v2


def fixture_stage(
    stage, previous, baseline, verified, result, scratch, companion, *, test_executor=None
):
    before = read_database(AFTER)
    result["fixtureBefore"] = before
    expected = {key: previous[key] for key in CAPTURE_KEYS}
    if before["state"]["security"] != verified["state"]["security"]:
        raise ValueError("fixture-privilege-drift")
    result["fixtureBeforePreservation"] = {
        "baseline": preservation(baseline, before, legacy_rebuild=stage == "combined"),
        "predecessor": preservation(expected, before, legacy_rebuild=False),
    }
    if before != expected:
        raise ValueError("fixture-predecessor-state-drift")
    if stage in LEGACY and (
        any(before["compatibleSnapshot"][name]["count"] for name in LEGACY_EMPTY_TABLES)
        or before["compatibleSnapshot"][PRESERVATION_EXCEPTION]["count"] != 5
        or before["compatibleSnapshot"]["identity.installation"]
        != baseline["compatibleSnapshot"]["identity.installation"]
    ):
        raise ValueError("legacy-rebuild-state-outside-approved-fixtures")
    result["testRunStarted"] = False
    if stage == "audit-policy" and test_executor is not None:
        from slice0726_execution import legacy_empty

        legacy_empty(before)
    try:
        (test_executor or execute_tests)(stage, previous, scratch, companion, result)
    finally:
        if result["testRunStarted"]:
            observe_fixture_after(stage, baseline, before, result)
    if not result["testResult"]["passed"]:
        raise ValueError("live-tests-did-not-pass")
    if result["fixtureAfterObservation"] != "captured" or result.get("fixtureAfterFailure"):
        raise ValueError("fixture-after-state-not-verified")
    if stage == "audit-policy" and test_executor is not None:
        legacy_empty(result)


def observe_fixture_after(stage, baseline, before, result):
    try:
        after = read_database(AFTER)
    except Exception as error:
        result.update(
            fixtureAfterObservation="unavailable", fixtureAfterFailure=type(error).__name__
        )
        return
    result.update(after, fixtureAfterObservation="captured")
    try:
        if after["state"]["security"] != before["state"]["security"]:
            raise ValueError("fixture-after-privilege-drift")
        result["fixtureAfterPreservation"] = {
            "baseline": preservation(baseline, after, legacy_rebuild=stage in LEGACY),
            "predecessor": preservation(before, after, legacy_rebuild=stage in LEGACY),
        }
        if (
            after["compatibleSnapshot"]["identity.installation"]
            != baseline["compatibleSnapshot"]["identity.installation"]
        ):
            raise ValueError("legacy-installation-fixture-drift")
    except ValueError as error:
        result["fixtureAfterFailure"] = str(error)


def dispatch(args, sources, result, scratch, companion, original_sources=None):
    stage = args.stage
    if original_sources is None:
        original_sources = sources
    if stage == "review":
        result.update(offline_review(args, sources))
        return
    recovery_acceptance_tag = getattr(args, "recovery_acceptance", None)
    audit_acceptance = getattr(args, "audit_acceptance", None)
    pg_acceptance = getattr(args, "postgresql_acceptance", None)
    if stage == "combined" and pg_acceptance is not None:
        from run_slice0727_recovery import accepted_postgresql

        path, before = accepted_postgresql(pg_acceptance, sources)
        result["predecessor"] = {
            "tag": pg_acceptance,
            "sha256": digest(path),
            "postgresqlAcceptance": True,
        }
    elif stage == "postgresql" and audit_acceptance is not None:
        from run_slice0726_recovery import accepted_audit

        path, before = accepted_audit(audit_acceptance, sources)
        result["predecessor"] = {
            "tag": audit_acceptance,
            "sha256": digest(path),
            "auditAcceptance": True,
        }
    elif stage == "secret" and recovery_acceptance_tag is not None:
        path, before = recovery_acceptance(recovery_acceptance_tag, sources)
        result["predecessor"] = {
            "tag": recovery_acceptance_tag,
            "sha256": digest(path),
            "recoveryAcceptance": True,
        }
    else:
        path, before = predecessor(args.previous, STAGES[STAGES.index(stage) - 1], sources)
        result["predecessor"] = {"tag": args.previous, "sha256": digest(path)}
    for key in CONTINUATION_BINDINGS:
        if key in before:
            result[key] = before[key]
    if "originalSources" in before:
        # The recovery-aware chain propagates the frozen original source bindings so Stages
        # 08-16 validate the original preflight/verify records against their own bindings.
        original_sources = before["originalSources"]
    if stage == "closeout":
        result["disposition"] = "Owner review required; no acceptance implied"
        return
    result["postgresqlAccessed"] = True
    if stage == "preflight":
        data = read_database(BEFORE)
        if data["state"] != prior():
            raise ValueError("preflight-differs-from-accepted-ver03")
        result.update(data, preflightTag=args.tag)
        return
    baseline = predecessor(result["preflightTag"], "preflight", original_sources)[1]
    original = {key: baseline[key] for key in CAPTURE_KEYS}
    if stage == "verify-before":
        data = read_database(BEFORE)
        if data != original:
            raise ValueError("independent-predecessor-verification-failed")
    elif stage == "migrate":
        data = migration(original, result)
    elif stage in {"ledger-noop", "ledger-final"}:
        data = ledger({key: before[key] for key in original})
        result["ledgerNoop"] = True
    elif stage in FIXTURES:
        verified = predecessor(result["verifiedTag"], "verify", original_sources)[1]
        policy_config = getattr(args, "policy_config", None)
        if stage in {"audit-policy", *LEGACY} and policy_config is not None:
            from functools import partial

            from slice0726_execution import execute
            from slice0726_target import load_target

            target = load_target(policy_config)
            if "isolatedIdentity" in before and before["isolatedIdentity"] != target.identity:
                raise ValueError("continuation-policy-target-drift")
            executor = partial(execute, target=target, policy_before=before.get("isolatedAfter"))
            fixture_stage(
                stage,
                before,
                original,
                verified,
                result,
                scratch,
                companion,
                test_executor=executor,
            )
        else:
            fixture_stage(stage, before, original, verified, result, scratch, companion)
        return
    else:
        data = read_database(AFTER)
        if stage in {"verify", "capture", "verify-after", "preservation"} and data != {
            key: before[key] for key in original
        }:
            raise ValueError("independent-post-migration-state-drift")
        if stage == "verify":
            result["verifiedTag"] = args.tag
            require_preserved(original, data, unchanged=True)
        if stage == "preservation":
            result["historicalSubset"] = require_preserved(original, data, unchanged=False)
    result.update(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=STAGES, required=True)
    parser.add_argument("--tag", required=True)
    parser.add_argument("--previous")
    parser.add_argument("--recovery-acceptance")
    parser.add_argument("--audit-acceptance")
    parser.add_argument("--postgresql-acceptance")
    parser.add_argument("--policy-config")
    for name in ("offline", "quality", "foundation"):
        parser.add_argument(f"--{name}-tag")
    for name in ("review", "read-only", "migration", "fixtures", "legacy-fixture-rebuild"):
        parser.add_argument(f"--authorize-{name}", action="store_true")
    args = parser.parse_args()
    try:
        authorize(args)
        if (args.stage in {"audit-policy", *LEGACY}) != (args.policy_config is not None):
            raise ValueError("explicit-policy-config-only-for-multi-target-stages")
        if TAG.fullmatch(args.tag) is None:
            raise ValueError("invalid-tag")
    except ValueError as error:
        parser.error(str(error))
    output = ROOT / f"docs/slice-07-2-2-live-{args.tag}.json"
    companion = output.with_name(output.stem + "-companion.json")
    interlock = ROOT / "docs/.slice0722-owner"
    interlock.mkdir()
    try:
        with reserve(output, companion), TemporaryDirectory(dir=ROOT / "docs") as folder:
            result = {
                "stage": args.stage,
                "tag": args.tag,
                "passed": False,
                "command": ["python", "-B", "scripts/run_slice072_handoff.py", *sys.argv[1:]],
                "postgresqlAccessed": False,
                "postgresqlTestsExecuted": False,
                "migrationExecuted": False,
                "productionExecuted": False,
            }
            try:
                _, sources = verify_inputs()
                result["sources"] = sources
                dispatch(args, sources, result, Path(folder), companion)
                if sources != verify_inputs()[1]:
                    raise ValueError("handoff-source-drift")
                result["passed"] = True
            except Exception as error:
                result["failureCategory"] = type(error).__name__
            if companion.is_file():
                result["companionSha256"] = digest(companion)
            result["exitCode"] = int(not result["passed"])
            publish_json(output, result)
            print(f"{output.relative_to(ROOT).as_posix()} exit={result['exitCode']}")
            return result["exitCode"]
    finally:
        interlock.rmdir()


if __name__ == "__main__":
    sys.exit(main())

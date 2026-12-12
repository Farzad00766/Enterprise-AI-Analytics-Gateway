"""Exact Stage 09–11 test partitions and target-local execution evidence."""

import os
from contextlib import contextmanager, nullcontext

import run_slice072_handoff as handoff
from slice0726_fixture import legacy_execution
from slice0726_function_acl import security_equivalent
from slice0726_target import policy_execution, read_policy

POLICY_IDS = frozenset(
    "test_policy_postgresql.PolicyPostgresTests." + name
    for name in (
        "test_real_membership_revocation_blocks_issued_policy_handle",
        "test_real_resolver_allows_only_composed_synthetic_result",
    )
)


def partition(ids, postgresql_ids):
    if len(set(ids)) != len(ids) or not POLICY_IDS.issubset(set(ids) & set(postgresql_ids)):
        raise ValueError("unapproved-stage-test-partition")
    pg = set(postgresql_ids)
    return {
        "offline": sorted(set(ids) - pg),
        "canonical": sorted((set(ids) & pg) - POLICY_IDS),
        "policy": sorted(POLICY_IDS),
    }


def legacy_empty(capture):
    if any(capture["compatibleSnapshot"][name]["count"] for name in handoff.LEGACY_EMPTY_TABLES):
        raise ValueError("canonical-legacy-empty-drift")


def preserve_policy(before, after):
    if (
        before["rowCommitments"]["identity.throttles"]
        != after["rowCommitments"]["identity.throttles"]
    ):
        raise ValueError("isolated-policy-throttle-mutation")
    return handoff.preservation(before, after, legacy_rebuild=False)


@contextmanager
def offline_environment():
    original = {
        key: os.environ.pop(key) for key in list(os.environ) if handoff.fixture_variable(key)
    }
    try:
        yield
    finally:
        for key in list(os.environ):
            if handoff.fixture_variable(key):
                del os.environ[key]
        os.environ.update(original)


def check_population(result, expected):
    if (
        len(set(expected)) != len(expected)
        or result["ids"] != expected
        or result["testsRun"] != len(expected)
        or result["passedCount"] != len(expected)
        or result["passed"] is not True
        or result["failures"]
        or result["errors"]
        or result["skips"]
        or result["outcomes"] != dict.fromkeys(expected, "passed")
    ):
        raise ValueError("unapproved-component-test-results")


def verify_regression(stage, record, parent):
    pg_ids = record["postgresqlIds"]
    allowed = pg_ids + (record["offlineIds"] if stage == "combined" else [])
    groups = partition(allowed, pg_ids)
    if (
        set(record["components"]) != set(groups)
        or record["isolatedIdentity"] != parent["isolatedIdentity"]
        or record["isolatedBefore"] != parent["isolatedAfter"]
        or record["isolatedAfterObservation"] != "captured"
        or record.get("isolatedPreservationFailed")
        or record["fixtureBefore"] != {key: parent[key] for key in handoff.CAPTURE_KEYS}
        or record["fixtureAfterObservation"] != "captured"
        or record.get("fixtureAfterFailure")
    ):
        raise ValueError("unapproved-multi-target-regression-evidence")
    for name, ids in groups.items():
        check_population(record["components"][name], ids)
    if record["components"]["policy"].get("targetIdentity") != record["isolatedIdentity"]:
        raise ValueError("policy-component-target-drift")
    isolated = record["isolatedAfter"]
    if not security_equivalent(
        isolated["state"]["security"], record["fixtureBefore"]["state"]["security"]
    ):
        raise ValueError("isolated-regression-catalog-drift")
    preserve_policy(record["isolatedBefore"], isolated)
    canonical = {key: record[key] for key in handoff.CAPTURE_KEYS}
    if canonical["state"]["security"] != record["fixtureBefore"]["state"]["security"]:
        raise ValueError("canonical-regression-catalog-drift")
    handoff.preservation(record["fixtureBefore"], canonical, legacy_rebuild=True)


def execute(
    stage,
    reviewed,
    scratch,
    companion,
    evidence,
    *,
    target,
    policy_before,
    plans=None,
    only_policy=False,
):
    if target is None:
        raise ValueError("explicit-isolated-policy-target-required")
    with handoff.fixture_environment(stage), handoff.benchmark_output(scratch) as benchmark:
        tests = handoff.discover_fixture_tests(stage, reviewed)
        if only_policy:
            if stage != "postgresql":
                raise ValueError("policy-repeat-stage-required")
            tests = [test for test in tests if test.id() in POLICY_IDS]
        by_id = {test.id(): test for test in tests}
        ids = sorted(by_id)
        groups = partition(ids, reviewed["postgresqlIds"])
        if plans is not None and groups != plans:
            raise ValueError("reviewed-stage-population-drift")
        for test in tests:
            if getattr(type(test), "__unittest_skip__", False) or getattr(
                getattr(test, test._testMethodName), "__unittest_skip__", False
            ):
                raise ValueError("unapproved-discovery-skip")
        observed = read_policy(target)
        if (
            not security_equivalent(
                observed["state"]["security"], evidence["fixtureBefore"]["state"]["security"]
            )
            or policy_before is not None
            and observed != policy_before
        ):
            raise ValueError("isolated-policy-before-drift")
        evidence.update(
            testRunStarted=True,
            testRunCompleted=False,
            postgresqlTestsExecuted=False,
            isolatedIdentity=target.identity,
            isolatedBefore=observed,
            components={},
            discoveredTestIds=ids,
        )
        try:
            with offline_environment():
                run_group(evidence, groups, by_id, "offline")
            if stage in handoff.LEGACY and groups["canonical"]:
                handoff.allocate_fixture_namespace()
                consent = legacy_execution(stage, os.environ["EAAG_SLICE02_RUN_ID"])
            else:
                consent = nullcontext()
            with consent:
                run_group(evidence, groups, by_id, "canonical")
            with policy_execution(target):
                run_group(evidence, groups, by_id, "policy")
        finally:
            try:
                after = read_policy(target)
                evidence.update(isolatedAfter=after, isolatedAfterObservation="captured")
                if not security_equivalent(
                    after["state"]["security"], observed["state"]["security"]
                ):
                    raise ValueError("isolated-policy-catalog-drift")
                evidence["isolatedPreservation"] = preserve_policy(observed, after)
            except Exception:
                # Do not replace a primary test or orchestration exception.
                evidence["isolatedPreservationFailed"] = True
                evidence.setdefault("isolatedAfterObservation", "unavailable")
            if benchmark.is_file():
                handoff.publish_bytes(companion, benchmark.read_bytes())
        if evidence.get("isolatedPreservationFailed"):
            raise ValueError("isolated-policy-after-state-unverified")
        results = evidence["components"]
        evidence.update(
            testRunCompleted=True,
            postgresqlReportedCases=sum(len(groups[k]) for k in ("canonical", "policy")),
            testResult={
                "ids": ids,
                "outcomes": dict.fromkeys(ids, "passed"),
                "testsRun": len(ids),
                "passedCount": len(ids),
                "failures": 0,
                "errors": 0,
                "skips": 0,
                "passed": True,
            },
        )
        return results


def run_group(evidence, groups, by_id, name):
    expected = groups[name]
    include = set(expected)
    tests = [test for key, test in by_id.items() if key in include]
    if name != "offline":
        evidence["postgresqlTestsExecuted"] = None
    if expected:
        historical_attestation = any(
            name.startswith(
                ("test_diagnose_slice0726_target.", "test_slice0726_function_catalog_proof.")
            )
            for name in expected
        )
        if historical_attestation:
            from slice0726_candidate04 import historical_tests

            with historical_tests(None):
                result = handoff.run_population(tests, bounded_diagnostics=True)
        else:
            result = handoff.run_population(tests, bounded_diagnostics=True)
    else:
        result = {
            "ids": [],
            "outcomes": {},
            "testsRun": 0,
            "passedCount": 0,
            "failures": 0,
            "errors": 0,
            "skips": 0,
            "passed": True,
        }
    if "componentTags" in evidence:
        result["componentTag"] = evidence["componentTags"][name]
    if name == "policy":
        result["targetIdentity"] = evidence["isolatedIdentity"]
    evidence["components"][name] = result
    if name != "offline":
        earlier = evidence["components"].get("canonical", {}).get("testsRun", 0)
        evidence["postgresqlTestsExecuted"] = earlier + result["testsRun"] > 0
    check_population(result, expected)

"""Separately authorized Attribution assessment, approval and one Stage 07 attempt."""

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from audit_lease_evidence import decode_json, publish_json, reserve
from run_slice071_handoff import TAG
from run_slice072_handoff import (
    AFTER,
    CAPTURE_KEYS,
    execute_tests,
    fixture_stage,
    offline_review,
    predecessor,
    preservation,
    read_database,
)
from run_slice0723_offline import ROOT, SLICE, digest, verify_inputs
from slice0723_race import TEST

FAILED = "docs/slice-07-2-2-live-v722-attr.json"
NOOP = "docs/slice-07-2-2-live-v722-noop.json"
PREFLIGHT = "docs/slice-07-2-2-live-v722-pre.json"
FAILED_SHA = "4da03f916bd6fccc5b532cb7551d84def7fb44edfee3dee3ff52b279293265d2"
NOOP_SHA = "835537be8c01dca8e891af45269d1ec6ed0de533c2819ef20d19a841c7de96e4"
KINDS = {
    "review": "offline-review",
    "assess": "read-only-assessment",
    "approve": "recovery-checkpoint",
    "attempt": "attribution-attempt",
}
# The security proof requires an exact, completed observation and a committed dispatch latch
# that made the contender return BLOCKED. A rolled-back dispatch with a confirmed contender can
# never satisfy it; waitVisible is a diagnostic observation, not a completion requirement.
REQUIRED_RACE_FACTS = {
    "participantsIdentified": True,
    "expectedAdvisoryLock": True,
    "exactBlockingRelationship": True,
    "latchReasonMatches": True,
    "observationOutcome": "completed",
    "dispatchOutcome": "committed",
    "admissionStatus": "integrity-blocked",
}


def completed_durable_latch(diagnostics):
    """The durable-latch boundary must be entered then completed, with no failed outcome.

    A ``completed`` outcome is only accepted after a preceding ``entered`` outcome; a
    reversed sequence (completed before entered) is rejected.
    """
    entered = completed = False
    for event in diagnostics.get("events", []):
        if event.get("boundary") != "durable-latch":
            continue
        outcome = event.get("outcome")
        if outcome == "entered":
            entered = True
        elif outcome == "completed":
            if not entered:
                return False
            completed = True
        elif outcome in {"error", "timeout"}:
            return False
    return entered and completed


def race_acceptance(diagnostics):
    """All required facts plus a completed durable-latch proof, with no case errors."""
    facts = diagnostics.get("facts", {})
    if diagnostics.get("testErrors") != []:
        return False
    if any(facts.get(key) != value for key, value in REQUIRED_RACE_FACTS.items()):
        return False
    return completed_durable_latch(diagnostics)


CONSENT = {
    "review": (True, False, False, False),
    "assess": (False, True, False, False),
    "approve": (False, False, True, False),
    "attempt": (False, True, True, True),
}


def canonical_sha(value):
    data = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(data.encode()).hexdigest()


def capture_fields(value):
    return {key: value[key] for key in CAPTURE_KEYS}


def check_retained(after, observed, baseline, before):
    if observed != after or observed["state"]["revision"] != AFTER:
        raise ValueError("unapproved-recovery-state-drift")
    if observed["state"]["security"] != before["state"]["security"]:
        raise ValueError("recovery-catalog-drift")
    for prior in (baseline, before):
        preservation(prior, observed, legacy_rebuild=False)


def original_chain(prechange):
    sources = prechange["originalSources"]
    chain = prechange["chain"]
    if chain[FAILED] != FAILED_SHA or chain[NOOP] != NOOP_SHA:
        raise ValueError("unapproved-recovery-anchor")
    for path, fingerprint in chain.items():
        if digest(ROOT / path) != fingerprint:
            raise ValueError("original-chain-drift")
    _, accepted = predecessor("v722-noop", "ledger-noop", sources)
    failed = decode_json((ROOT / FAILED).read_bytes())
    if (
        failed["stage"] != "attribution"
        or failed["tag"] != "v722-attr"
        or failed["predecessor"] != {"tag": "v722-noop", "sha256": NOOP_SHA}
        or failed["passed"] is not False
        or failed["exitCode"] != 1
        or failed["sources"] != sources
        or failed["fixtureAfterObservation"] != "captured"
        or failed.get("fixtureAfterFailure") is not None
        or failed["testResult"]["outcomes"].get(TEST) != "error"
    ):
        raise ValueError("unapproved-failed-stage")
    before = capture_fields(failed["fixtureBefore"])
    after = capture_fields(failed)
    baseline = capture_fields(decode_json((ROOT / PREFLIGHT).read_bytes()))
    if before != capture_fields(accepted):
        raise ValueError("failed-before-differs-from-accepted-noop")
    check_retained(after, after, baseline, before)
    return baseline, before, after


V723_FAILED = "docs/slice-07-2-3-recovery-attempt-v723-attempt01.json"
V723_FAILED_SHA = "29a12d428829659a385752ea2323e5d4bccb19c13cc2431be2b2aa568eb3fe0c"
V723_REVIEW = "docs/slice-07-2-3-recovery-review-v723-review.json"
V723_REVIEW_SHA = "877daf30c694234aeb2a1da57aa2ba87c200f2c9e125fa3aa7e74c50f876b86e"
V723_ASSESS = "docs/slice-07-2-3-recovery-assess-v723-assess.json"
V723_ASSESS_SHA = "66e3944f2a66c498f47a57d10e6327aca73b72f2f265cdc427d54f40ba2ec6aa"
V723_CHECKPOINT = "docs/slice-07-2-3-recovery-approve-v723-checkpoint.json"
V723_CHECKPOINT_SHA = "15fa11762397dc108d09933f2255fe0dec4208c99c846e02930e7f512812249c"


def _bound_prior_report(path, expected_sha, kind, stage, tag):
    if digest(ROOT / path) != expected_sha:
        raise ValueError("unapproved-prior-recovery-anchor")
    record = decode_json((ROOT / path).read_bytes())
    if (
        record.get("kind") != kind
        or record.get("stage") != stage
        or record.get("tag") != tag
        or record.get("passed") is not True
        or record.get("exitCode") != 0
    ):
        raise ValueError("unapproved-prior-recovery-record")
    return record


def bound_prior_recovery():
    """Validate the complete consumed Slice 07.2.3 recovery chain and its consumption marker.

    Binds the exact review, assessment and checkpoint reports, the checkpoint's authorization of
    the exact attempt tag and assessment link, and the durable consumption marker's recorded
    bindings. Returns the immutable continuation bindings carried into every new report.
    """
    review = _bound_prior_report(
        V723_REVIEW, V723_REVIEW_SHA, "offline-review", "review", "v723-review"
    )
    assessment = _bound_prior_report(
        V723_ASSESS, V723_ASSESS_SHA, "read-only-assessment", "assess", "v723-assess"
    )
    checkpoint = _bound_prior_report(
        V723_CHECKPOINT, V723_CHECKPOINT_SHA, "recovery-checkpoint", "approve", "v723-checkpoint"
    )
    if (
        review.get("tag") != "v723-review"
        or checkpoint.get("authorizedAttemptTag") != "v723-attempt01"
        or checkpoint.get("assessment") != {"tag": "v723-assess", "sha256": V723_ASSESS_SHA}
        or assessment.get("review") != {"tag": "v723-review", "sha256": V723_REVIEW_SHA}
    ):
        raise ValueError("unapproved-prior-recovery-linkage")
    marker = ROOT / f"docs/.slice0723-used-{V723_ASSESS_SHA}"
    if not (marker / "attempt.json").is_file():
        raise ValueError("unapproved-consumption-marker-missing")
    if decode_json((marker / "attempt.json").read_bytes()) != {
        "assessmentSha256": V723_ASSESS_SHA,
        "checkpointSha256": V723_CHECKPOINT_SHA,
        "tag": "v723-attempt01",
    }:
        raise ValueError("unapproved-consumption-marker-bindings")
    bindings = {
        "review": {"tag": "v723-review", "sha256": V723_REVIEW_SHA},
        "assessment": {"tag": "v723-assess", "sha256": V723_ASSESS_SHA},
        "checkpoint": {"tag": "v723-checkpoint", "sha256": V723_CHECKPOINT_SHA},
        "failedAttempt": {"tag": "v723-attempt01", "sha256": V723_FAILED_SHA},
    }
    return bindings, assessment


def continuation_chain(prechange):
    """Bind the second failed attempt (v723-attempt01) on top of the original v722 chain.

    The continuation never recovers against the obsolete v722-attr endpoint. It requires exact
    historical linkage from the retained v722 failed after-state to the second attempt's
    before-state, preserves all historical and both failed-attempt additions, and carries the
    immutable prior-recovery bindings into every new report.
    """
    baseline, before_v722, after_v722 = original_chain(prechange)
    bindings, assessment = bound_prior_recovery()
    if digest(ROOT / V723_FAILED) != V723_FAILED_SHA:
        raise ValueError("unapproved-v723-failed-anchor")
    failed = decode_json((ROOT / V723_FAILED).read_bytes())
    if (
        failed["kind"] != "attribution-attempt"
        or failed["stage"] != "attempt"
        or failed["tag"] != "v723-attempt01"
        or failed["passed"] is not False
        or failed["exitCode"] != 1
        or failed["fixtureAfterObservation"] != "captured"
        or failed.get("fixtureAfterFailure") is not None
        or failed["testResult"]["outcomes"].get(TEST) != "error"
        or failed["acceptedAndFailedChain"] != prechange["chain"]
        or failed.get("checkpoint") != {"tag": "v723-checkpoint", "sha256": V723_CHECKPOINT_SHA}
    ):
        raise ValueError("unapproved-v723-failed-stage")
    before = capture_fields(failed["fixtureBefore"])
    after = capture_fields(failed)
    # Exact historical linkage: the second attempt's before-state equals the prior approved
    # assessment capture and the retained v722-attr after-state.
    if before != after_v722 or capture_fields(assessment["observed"]) != after_v722:
        raise ValueError("v723-before-differs-from-v722-after")
    check_retained(after, after, baseline, before)
    return baseline, before, after, bindings


def evidence_path(stage, tag):
    if not isinstance(tag, str) or TAG.fullmatch(tag) is None:
        raise ValueError("invalid-recovery-tag")
    return ROOT / f"docs/slice-{SLICE}-recovery-{stage}-{tag}.json"


def authorize(args):
    consent = (
        args.authorize_review,
        args.authorize_read_only,
        args.authorize_architecture_owner,
        args.authorize_fixtures,
    )
    if consent != CONSENT[args.stage]:
        raise ValueError("unexpected-recovery-authorization")
    needs_review = args.stage in {"assess", "approve", "attempt"}
    if needs_review != (args.review_tag is not None) or needs_review != (
        args.review_sha is not None
    ):
        raise ValueError("unexpected-recovery-review-predecessor")
    needs_previous = args.stage in {"approve", "attempt"}
    if needs_previous != (args.previous is not None) or needs_previous != (
        args.previous_sha is not None
    ):
        raise ValueError("unexpected-recovery-predecessor")
    if (args.stage == "approve") != (args.attempt_tag is not None):
        raise ValueError("unexpected-bound-attempt-tag")
    for value in (args.tag, args.previous, args.attempt_tag, args.review_tag):
        if value is not None and TAG.fullmatch(value) is None:
            raise ValueError("invalid-recovery-tag")
    for sha in (args.reviewed_source_sha, args.previous_sha, args.review_sha):
        if sha is not None and re.fullmatch(r"[a-f0-9]{64}", sha) is None:
            raise ValueError("invalid-approved-digest")


def bound_evidence(stage, tag, sha, context):
    path = evidence_path(stage, tag)
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != sha:
        raise ValueError("approved-recovery-evidence-drift")
    record = decode_json(data)
    if (
        record["kind"] != KINDS[stage]
        or record["stage"] != stage
        or record["tag"] != tag
        or record["passed"] is not True
        or record["exitCode"] != 0
        or record["fixtureExecutionAuthorized"] is not False
        or record["postgresqlAccessed"] is not (stage == "assess")
        or any(
            record[key] is not False
            for key in (
                "attemptStarted",
                "postgresqlTestsExecuted",
                "migrationExecuted",
                "productionExecuted",
                "attributionAccepted",
                "stage08Authorized",
            )
        )
        or any(record[key] != value for key, value in context.items())
    ):
        raise ValueError("unapproved-recovery-evidence")
    return record


def bound_review(tag, sha, context):
    """The assessment, checkpoint and attempt stages bind the exact successful offline-review
    record: its tag, independently approved report SHA-256, source sets, chain and evidence."""
    path = evidence_path("review", tag)
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != sha:
        raise ValueError("approved-review-evidence-drift")
    record = decode_json(data)
    if (
        record["kind"] != "offline-review"
        or record["stage"] != "review"
        or record["tag"] != tag
        or record["passed"] is not True
        or record["exitCode"] != 0
        or record["postgresqlAccessed"] is not False
        or record["fixtureExecutionAuthorized"] is not False
        or any(
            record[key] is not False
            for key in (
                "attemptStarted",
                "postgresqlTestsExecuted",
                "migrationExecuted",
                "productionExecuted",
                "attributionAccepted",
                "stage08Authorized",
            )
        )
        or any(record.get(key) != value for key, value in context.items())
    ):
        raise ValueError("unapproved-recovery-review")
    return record


def consume(assessment_sha, checkpoint_sha, attempt_tag):
    # Created exclusively before any attempt can run. Kept after every outcome.
    path = ROOT / f"docs/.slice0723-used-{assessment_sha}"
    path.mkdir()
    publish_json(
        path / "attempt.json",
        {
            "assessmentSha256": assessment_sha,
            "checkpointSha256": checkpoint_sha,
            "tag": attempt_tag,
        },
    )


def dispatch(args, result, scratch, companion):
    authorize(args)
    prechange, sources = verify_inputs()
    source_sha = canonical_sha(sources)
    if args.reviewed_source_sha != source_sha:
        raise ValueError("independently-reviewed-source-digest-required")
    # The operational recovery path binds the latest failed endpoint through the continuation
    # chain, which internally validates the immutable original v722 chain as a prerequisite.
    baseline, before, after, continuation = continuation_chain(prechange)
    reviewed = offline_review(args, sources, slice_name=SLICE)
    if (
        not set(prechange["offlineIds"]).issubset(reviewed["offlineIds"])
        or reviewed["postgresqlIds"] != prechange["postgresqlIds"]
    ):
        raise ValueError("recovery-regression-identifier-drift")
    context = {
        "acceptedAndFailedChain": prechange["chain"],
        "originalSources": prechange["originalSources"],
        "sources": sources,
        "approvedSourceSha256": source_sha,
        "offlineEvidence": reviewed["offlineEvidence"],
        "failedStagePassed": False,
        "failedBeforeSha256": canonical_sha(before),
        "failedAfterSha256": canonical_sha(after),
        "continuation": continuation,
    }
    if args.stage != "review":
        # Assessment, checkpoint and attempt all bind the exact successful offline-review record
        # before any PostgreSQL access or fixture execution is possible.
        bound_review(args.review_tag, args.review_sha, context)
        context["review"] = {"tag": args.review_tag, "sha256": args.review_sha}
    result.update(context)
    if args.stage == "review":
        return
    if args.stage == "assess":
        result["postgresqlAccessed"] = True
        observed = read_database(AFTER)
        check_retained(after, observed, baseline, before)
        result.update(observed=observed, observedSha256=canonical_sha(observed))
        return
    if args.stage == "approve":
        assessment = bound_evidence("assess", args.previous, args.previous_sha, context)
        check_retained(after, assessment["observed"], baseline, before)
        if assessment["observedSha256"] != canonical_sha(after):
            raise ValueError("assessment-observation-binding-drift")
        # Approving a second checkpoint for the same assessment cannot reset its consumption.
        use = ROOT / f"docs/.slice0723-used-{args.previous_sha}"
        if use.exists() or evidence_path("attempt", args.attempt_tag).exists():
            raise ValueError("assessment-or-attempt-already-used")
        result.update(
            approval="architecture-owner-cli-attestation",
            assessment={"tag": args.previous, "sha256": args.previous_sha},
            observedSha256=assessment["observedSha256"],
            authorizedStage="attribution",
            authorizedAttemptTag=args.attempt_tag,
        )
        return
    checkpoint = bound_evidence("approve", args.previous, args.previous_sha, context)
    if (
        checkpoint["approval"] != "architecture-owner-cli-attestation"
        or checkpoint["authorizedStage"] != "attribution"
        or checkpoint["authorizedAttemptTag"] != args.tag
    ):
        raise ValueError("unapproved-attribution-attempt")
    link = checkpoint["assessment"]
    assessment = bound_evidence("assess", link["tag"], link["sha256"], context)
    if checkpoint["observedSha256"] != assessment["observedSha256"] or (
        assessment["observedSha256"] != canonical_sha(assessment["observed"])
    ):
        raise ValueError("checkpoint-observation-binding-drift")
    check_retained(after, assessment["observed"], baseline, before)
    result["checkpoint"] = {"tag": args.previous, "sha256": args.previous_sha}
    consume(link["sha256"], args.previous_sha, args.tag)
    result["attemptStarted"] = True
    result["postgresqlAccessed"] = True
    # The existing fixture stage independently reads and verifies exact equality before
    # discovery, then compares both migration baseline and full failed-run commitments.
    fixture_stage(
        "attribution",
        {**assessment["observed"], **reviewed},
        baseline,
        before,
        result,
        scratch,
        companion,
        test_executor=execute_diagnostic_tests,
    )
    diagnostics = result.get("raceDiagnostics", {})
    if not race_acceptance(diagnostics):
        raise ValueError("required-race-diagnostics-unavailable")


def execute_diagnostic_tests(stage, reviewed, scratch, companion, evidence):
    from slice0723_race import RaceDiagnostics

    diagnostics = RaceDiagnostics()
    try:
        with diagnostics.activate():
            execute_tests(stage, reviewed, scratch, companion, evidence, diagnostics=diagnostics)
    finally:
        try:
            evidence["raceDiagnostics"] = diagnostics.snapshot()
        except Exception:
            evidence["raceDiagnosticsUnavailable"] = True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=KINDS, required=True)
    parser.add_argument("--tag", required=True)
    parser.add_argument("--reviewed-source-sha", required=True)
    parser.add_argument("--review-tag")
    parser.add_argument("--review-sha")
    parser.add_argument("--previous")
    parser.add_argument("--previous-sha")
    parser.add_argument("--attempt-tag")
    for name in ("offline", "quality", "foundation"):
        parser.add_argument(f"--{name}-tag", required=True)
    for name in ("review", "read-only", "architecture-owner", "fixtures"):
        parser.add_argument(f"--authorize-{name}", action="store_true")
    args = parser.parse_args()
    try:
        authorize(args)
    except ValueError as error:
        parser.error(str(error))
    output = evidence_path(args.stage, args.tag)
    companion = output.with_name(output.stem + "-companion.json")
    interlock = ROOT / "docs/.slice0722-owner"
    interlock.mkdir()
    try:
        with reserve(output, companion), TemporaryDirectory(dir=ROOT / "docs") as folder:
            result = {
                "kind": KINDS[args.stage],
                "stage": args.stage,
                "tag": args.tag,
                "passed": False,
                "postgresqlAccessed": False,
                "postgresqlTestsExecuted": False,
                "attemptStarted": False,
                "fixtureExecutionAuthorized": args.stage == "attempt",
                "migrationExecuted": False,
                "productionExecuted": False,
                "attributionAccepted": False,
                "stage08Authorized": False,
            }
            try:
                dispatch(args, result, Path(folder), companion)
                if verify_inputs()[1] != result["sources"]:
                    raise ValueError("recovery-source-drift")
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

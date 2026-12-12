"""Slice 07.2.5 Attribution recovery acceptance: owner-operated, bounded, offline.

Binds the complete recovery chain — original accepted Stages 01-06 and the frozen failed
`v722-attr`, the consumed Slice 07.2.3 review/assessment/checkpoint and failed
`v723-attempt01`, and the successful candidate11 `v724` review/assessment/checkpoint/attempt —
and emits an `attribution-acceptance` record in a distinct evidence namespace.

The acceptance record sets `attributionAccepted=true` on itself only. It never rewrites any
historical evidence and never authorizes or executes Stage 08.
"""

import argparse
import hashlib
import re
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from audit_lease_evidence import decode_json, publish_json, reserve
from run_slice071_handoff import TAG
from run_slice072_handoff import rebind_offline
from run_slice0723_offline import ROOT, digest, verify_inputs
from run_slice0723_recovery import (
    AFTER,
    V723_REVIEW,
    V723_REVIEW_SHA,
    _bound_prior_report,
    canonical_sha,
    capture_fields,
    check_retained,
    continuation_chain,
    offline_review,
    race_acceptance,
    read_database,
)
from run_slice0725_offline import approved_population

SLICE = "07-2-5"

V724_REVIEW = "docs/slice-07-2-3-recovery-review-v724-review.json"
V724_REVIEW_SHA = "28aaed38e05643d6428604904fbd6e0ef0ab8b48f8178b48f3e134532c5ec180"
V724_ASSESS = "docs/slice-07-2-3-recovery-assess-v724-assess.json"
V724_ASSESS_SHA = "a83fb6b539279376465a16059cbf5d31b08d3f2a0621841f9cad054992edbac4"
V724_CHECKPOINT = "docs/slice-07-2-3-recovery-approve-v724-checkpoint.json"
V724_CHECKPOINT_SHA = "0cc8fe41bc511d5d0dae4d734fff461f230902014d0e9138635151e4dc440597"
V724_ATTEMPT = "docs/slice-07-2-3-recovery-attempt-v724-attempt01.json"
V724_ATTEMPT_SHA = "b0e94dd38ce79d766ae59562aada7ef8f0e27ccb2002884ed71ad610327b695a"
CANDIDATE11_SOURCE_DIGEST = "6686b009f92ed955ada7769407cfc533ea767594fc7b6cf3a6611fe5ef5efcb3"
# The original chain's stage tags carried by every successor stage for baseline and verified
# lookups. They are pinned by the accepted chain and never change.
PREFLIGHT_TAG = "v722-pre"
VERIFIED_TAG = "v722-verify"

# The complete Stage 07 Attribution population: the committed-latch race plus the three
# preserved security assertions and the three attribution chain cases. All must pass.
ATTRIBUTION_TEST_IDS = (
    "test_secret_attribution_postgresql.SecretAttributionPostgresTests."
    "test_committed_latch_wins_independent_protected_admission_race",
    "test_secret_attribution_postgresql.SecretAttributionPostgresTests."
    "test_conflicting_duplicate_rejected_and_equivalent_replay_idempotent",
    "test_secret_attribution_postgresql.SecretAttributionPostgresTests."
    "test_existing_roles_do_not_gain_direct_audit_table_access",
    "test_secret_attribution_postgresql.SecretAttributionPostgresTests."
    "test_mixed_version_chain_is_consistent",
    "test_secret_attribution_postgresql.SecretAttributionPostgresTests."
    "test_organization_versioned_append_and_readback",
    "test_secret_attribution_postgresql.SecretAttributionPostgresTests."
    "test_workspace_ownership_capability_is_narrow_and_public_revoked",
    "test_secret_attribution_postgresql.SecretAttributionPostgresTests."
    "test_workspace_versioned_append_requires_owned_workspace",
)

KINDS = {"review": "offline-review", "accept": "attribution-acceptance"}
CONSENT = {
    "review": (True, False, False, False),
    "accept": (False, True, True, False),
}


def evidence_path(stage, tag):
    if not isinstance(tag, str) or TAG.fullmatch(tag) is None:
        raise ValueError("invalid-acceptance-tag")
    return ROOT / f"docs/slice-{SLICE}-live-{tag}.json"


def completed_boundary(events, name):
    """A security boundary must be entered then completed, with no failed outcome."""
    entered = completed = False
    for event in events:
        if event.get("boundary") != name:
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


def acceptance_proof(attempt):
    """The successful attempt must prove the complete Attribution acceptance criterion.

    The seven expected identifiers must all pass with zero failures, errors and skips; the
    race diagnostics must satisfy the completed exact-lock observation, committed dispatch and
    correctly ordered durable-latch; and the blocked assertion, candidate absence and
    unrelated-scope boundaries must be completed. Observed timing, sample count and wait
    visibility are historical diagnostics, never acceptance criteria.
    """
    test_result = attempt.get("testResult", {})
    ids = test_result.get("ids", [])
    outcomes = test_result.get("outcomes", {})
    if sorted(ids) != sorted(ATTRIBUTION_TEST_IDS):
        raise ValueError("attribution-test-population-drift")
    if any(outcomes.get(name) != "passed" for name in ATTRIBUTION_TEST_IDS):
        raise ValueError("attribution-test-not-passed")
    if test_result.get("errors") or test_result.get("failures") or test_result.get("skips"):
        raise ValueError("attribution-test-outcome-mismatch")
    diagnostics = attempt.get("raceDiagnostics", {})
    if not race_acceptance(diagnostics):
        raise ValueError("attribution-race-proof-incomplete")
    if diagnostics.get("testIdentifier") != ATTRIBUTION_TEST_IDS[0]:
        raise ValueError("attribution-race-identifier-drift")
    events = diagnostics.get("events", [])
    for name in ("blocked-assertion", "candidate-absence", "unrelated-scope"):
        if not completed_boundary(events, name):
            raise ValueError("attribution-boundary-incomplete")
    return attempt


def bind_successful_chain(prechange):
    """Validate the complete recovery chain and return its retained captures and bindings."""
    baseline, _, after_v723, v723_bindings = continuation_chain(prechange)
    review = _bound_prior_report(
        V724_REVIEW, V724_REVIEW_SHA, "offline-review", "review", "v724-review"
    )
    assessment = _bound_prior_report(
        V724_ASSESS, V724_ASSESS_SHA, "read-only-assessment", "assess", "v724-assess"
    )
    checkpoint = _bound_prior_report(
        V724_CHECKPOINT, V724_CHECKPOINT_SHA, "recovery-checkpoint", "approve", "v724-checkpoint"
    )
    if (
        review.get("tag") != "v724-review"
        or checkpoint.get("authorizedAttemptTag") != "v724-attempt01"
        or checkpoint.get("assessment") != {"tag": "v724-assess", "sha256": V724_ASSESS_SHA}
        or assessment.get("review") != {"tag": "v724-review", "sha256": V724_REVIEW_SHA}
        or checkpoint.get("review") != {"tag": "v724-review", "sha256": V724_REVIEW_SHA}
        or checkpoint.get("approvedSourceSha256") != CANDIDATE11_SOURCE_DIGEST
    ):
        raise ValueError("unapproved-successful-recovery-linkage")
    marker = ROOT / f"docs/.slice0723-used-{V724_ASSESS_SHA}"
    if not (marker / "attempt.json").is_file():
        raise ValueError("unapproved-v724-consumption-marker-missing")
    if decode_json((marker / "attempt.json").read_bytes()) != {
        "assessmentSha256": V724_ASSESS_SHA,
        "checkpointSha256": V724_CHECKPOINT_SHA,
        "tag": "v724-attempt01",
    }:
        raise ValueError("unapproved-v724-consumption-marker-bindings")
    if digest(ROOT / V724_ATTEMPT) != V724_ATTEMPT_SHA:
        raise ValueError("unapproved-successful-attempt-anchor")
    attempt = decode_json((ROOT / V724_ATTEMPT).read_bytes())
    if (
        attempt.get("kind") != "attribution-attempt"
        or attempt.get("stage") != "attempt"
        or attempt.get("tag") != "v724-attempt01"
        or attempt.get("passed") is not True
        or attempt.get("exitCode") != 0
        or attempt.get("fixtureAfterObservation") != "captured"
        or attempt.get("fixtureAfterFailure") is not None
        or attempt.get("checkpoint") != {"tag": "v724-checkpoint", "sha256": V724_CHECKPOINT_SHA}
        or attempt.get("review") != {"tag": "v724-review", "sha256": V724_REVIEW_SHA}
        or attempt.get("approvedSourceSha256") != CANDIDATE11_SOURCE_DIGEST
        or attempt.get("acceptedAndFailedChain") != prechange["chain"]
        or attempt.get("continuation") != v723_bindings
    ):
        raise ValueError("unapproved-successful-attempt")
    if capture_fields(attempt["fixtureBefore"]) != after_v723:
        raise ValueError("v724-before-differs-from-v723-after")
    after_success = capture_fields(attempt)
    check_retained(after_success, after_success, baseline, after_v723)
    if (
        canonical_sha(attempt["sources"]) != CANDIDATE11_SOURCE_DIGEST
        or review["sources"] != attempt["sources"]
        or attempt["offlineEvidence"] != review["offlineEvidence"]
    ):
        raise ValueError("candidate11-source-or-evidence-drift")
    prior_review = _bound_prior_report(
        V723_REVIEW, V723_REVIEW_SHA, "offline-review", "review", "v723-review"
    )
    for historical in (prior_review, review):
        rebind_offline(historical["offlineEvidence"], historical["sources"], slice_name="07-2-3")
    v724_bindings = {
        "review": {"tag": "v724-review", "sha256": V724_REVIEW_SHA},
        "assessment": {"tag": "v724-assess", "sha256": V724_ASSESS_SHA},
        "checkpoint": {"tag": "v724-checkpoint", "sha256": V724_CHECKPOINT_SHA},
        "successfulAttempt": {"tag": "v724-attempt01", "sha256": V724_ATTEMPT_SHA},
    }
    return baseline, after_v723, after_success, v723_bindings, v724_bindings, attempt


def authorize(args):
    consent = (
        args.authorize_review,
        args.authorize_read_only,
        args.authorize_architecture_owner,
        args.authorize_fixtures,
    )
    if consent != CONSENT[args.stage]:
        raise ValueError("unexpected-acceptance-authorization")
    if args.stage == "review":
        if args.previous is not None or args.previous_sha is not None:
            raise ValueError("unexpected-review-predecessor")
    elif args.previous is None or args.previous_sha is None:
        raise ValueError("acceptance-review-predecessor-required")
    for value in (args.tag, args.previous):
        if value is not None and TAG.fullmatch(value) is None:
            raise ValueError("invalid-acceptance-tag")
    for sha in (args.reviewed_source_sha, args.previous_sha):
        if sha is not None and re.fullmatch(r"[a-f0-9]{64}", sha) is None:
            raise ValueError("invalid-approved-digest")


def bound_review(tag, sha, context):
    path = evidence_path("review", tag)
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != sha:
        raise ValueError("approved-acceptance-review-drift")
    record = decode_json(data)
    if (
        record["kind"] != "offline-review"
        or record["stage"] != "review"
        or record["tag"] != tag
        or record["passed"] is not True
        or record["exitCode"] != 0
        or record["postgresqlAccessed"] is not False
        or any(
            record.get(key) is not False
            for key in (
                "fixtureExecutionAuthorized",
                "migrationExecuted",
                "productionExecuted",
                "postgresqlTestsExecuted",
                "readOnlyAuthorized",
                "architectureOwnerAuthorized",
            )
        )
        or record["attributionAccepted"] is not False
        or record["stage08Authorized"] is not False
        or any(record.get(key) != value for key, value in context.items())
    ):
        raise ValueError("unapproved-acceptance-review")
    return record


def acceptance_context(prechange, bridge_sources, reviewed, chain):
    _, _, after_success, v723_bindings, v724_bindings, attempt = chain
    approved = approved_population()
    offline_ids, pg_ids = reviewed["offlineIds"], reviewed["postgresqlIds"]
    if (
        not set(approved["offlineIds"]).issubset(offline_ids)
        or pg_ids != approved["postgresqlIds"]
        or len(set(offline_ids)) != len(offline_ids)
        or set(offline_ids).intersection(pg_ids)
    ):
        raise ValueError("acceptance-regression-identifier-drift")
    return {
        "acceptedAndFailedChain": prechange["chain"],
        "originalSources": prechange["originalSources"],
        "sources": attempt["sources"],
        "bridgeSources": bridge_sources,
        "approvedSourceSha256": CANDIDATE11_SOURCE_DIGEST,
        "bridgeSourceSha256": canonical_sha(bridge_sources),
        "offlineEvidence": reviewed["offlineEvidence"],
        "offlineIds": reviewed["offlineIds"],
        "postgresqlIds": reviewed["postgresqlIds"],
        "preflightTag": PREFLIGHT_TAG,
        "verifiedTag": VERIFIED_TAG,
        "continuation": v723_bindings,
        "successfulRecovery": v724_bindings,
        "failedStagePassed": False,
        "successfulAttemptSha256": V724_ATTEMPT_SHA,
        "retainedAfterSha256": canonical_sha(after_success),
    }


def validate_consumption(tag, record, bridge_sources):
    prechange, current_sources = verify_inputs()
    validate_bound_acceptance(
        tag, record, bridge_sources, prechange, current_sources=current_sources
    )


def validate_bound_acceptance(tag, record, bridge_sources, prechange, *, current_sources=None):
    """Rebind an acceptance against current or independently pinned historical sources."""
    if (
        record.get("kind") != KINDS["accept"]
        or record.get("stage") != "accept"
        or record.get("tag") != tag
        or record.get("passed") is not True
        or record.get("exitCode") != 0
        or record.get("attributionAccepted") is not True
        or any(
            record.get(key) is not True
            for key in (
                "postgresqlAccessed",
                "readOnlyAuthorized",
                "architectureOwnerAuthorized",
            )
        )
        or any(
            record.get(key) is not False
            for key in (
                "postgresqlTestsExecuted",
                "stage08Authorized",
                "migrationExecuted",
                "productionExecuted",
                "fixtureExecutionAuthorized",
            )
        )
    ):
        raise ValueError("unreviewed-recovery-acceptance")
    if (
        not bridge_sources
        or record.get("bridgeSources") != bridge_sources
        or record.get("bridgeSourceSha256") != canonical_sha(bridge_sources)
    ):
        raise ValueError("recovery-acceptance-bridge-source-drift")
    if current_sources is not None and current_sources != bridge_sources:
        raise ValueError("recovery-acceptance-current-source-drift")
    chain = bind_successful_chain(prechange)
    baseline, prior, retained, _, _, attempt = chain
    reviewed = rebind_offline(record["offlineEvidence"], bridge_sources, slice_name=SLICE)
    context = acceptance_context(prechange, bridge_sources, reviewed, chain)
    if any(record.get(key) != value for key, value in context.items()):
        raise ValueError("recovery-acceptance-context-drift")
    link = record["review"]
    bound_review(link["tag"], link["sha256"], context)
    observed = capture_fields(record)
    check_retained(retained, observed, baseline, prior)
    if record.get("observedSha256") != canonical_sha(observed):
        raise ValueError("recovery-acceptance-observed-digest-drift")
    acceptance_proof(attempt)


def dispatch(args, result, scratch, companion):
    authorize(args)
    prechange, bridge_sources = verify_inputs()
    if args.reviewed_source_sha != canonical_sha(bridge_sources):
        raise ValueError("independently-reviewed-source-digest-required")
    chain = bind_successful_chain(prechange)
    baseline, after_v723, after_success, _, _, attempt = chain
    reviewed = offline_review(args, bridge_sources, slice_name=SLICE)
    context = acceptance_context(prechange, bridge_sources, reviewed, chain)
    if args.stage != "review":
        bound_review(args.previous, args.previous_sha, context)
        context["review"] = {"tag": args.previous, "sha256": args.previous_sha}
    result.update(
        context,
        postgresqlTestsExecuted=False,
        architectureOwnerAuthorized=args.authorize_architecture_owner,
        readOnlyAuthorized=args.authorize_read_only,
    )
    if args.stage == "review":
        return
    result["postgresqlAccessed"] = True
    observed = read_database(AFTER)
    check_retained(after_success, observed, baseline, after_v723)
    result.update(observed)
    result["observedSha256"] = canonical_sha(observed)
    acceptance_proof(attempt)
    result["attributionAccepted"] = True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=tuple(KINDS), required=True)
    parser.add_argument("--tag", required=True)
    parser.add_argument("--reviewed-source-sha", required=True)
    parser.add_argument("--previous")
    parser.add_argument("--previous-sha")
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
    interlock = ROOT / "docs/.slice0725-owner"
    interlock.mkdir()
    try:
        with reserve(output, companion), TemporaryDirectory(dir=ROOT / "docs") as folder:
            result = {
                "kind": KINDS[args.stage],
                "stage": args.stage,
                "tag": args.tag,
                "passed": False,
                "postgresqlAccessed": False,
                "fixtureExecutionAuthorized": False,
                "migrationExecuted": False,
                "productionExecuted": False,
                "attributionAccepted": False,
                "stage08Authorized": False,
            }
            try:
                dispatch(args, result, Path(folder), companion)
                if verify_inputs()[1] != result["bridgeSources"]:
                    raise ValueError("acceptance-source-drift")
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

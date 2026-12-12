"""Owner-operated Stage 09 recovery following the reviewed recovery/acceptance pattern."""

import argparse
import hashlib
import re
import sys
from functools import partial
from pathlib import Path
from tempfile import TemporaryDirectory

import run_slice072_handoff as handoff
from audit_lease_evidence import decode_json, publish_json, reserve
from run_slice071_handoff import TAG
from run_slice0723_offline import ROOT, digest, verify_inputs
from run_slice0723_recovery import canonical_sha, capture_fields, check_retained, consume
from run_slice0725_acceptance import validate_bound_acceptance
from slice0726_candidate04 import historical_bindings
from slice0726_execution import check_population, execute, legacy_empty, partition
from slice0726_function_acl import security_equivalent
from slice0726_target import load_target, read_policy

SLICE = "07-2-6"
FROZEN = {
    "docs/slice-07-2-5-live-v725-review.json": (
        "88eada0fd43f09a4fcb3aec5865b9cfc5e4547f6fde75a722832b8967dd93c67"
    ),
    "docs/slice-07-2-5-live-v725-accept.json": (
        "b7a15c958f00d75cddb3784d0a10f5663bddbe044a705d7f6b49c6d9a2105643"
    ),
    "docs/slice-07-2-2-live-v725-secret.json": (
        "acc615b6b0d923aa3aa9247f6c6eda8ca836e5e52b4e0a9425beb886144df5c5"
    ),
    "docs/slice-07-2-2-live-v725-audit.json": (
        "777e08cd1a29cc35d5ec3c95fc8873c8cfbe68e776efe9eb60aede89ea9bbe3e"
    ),
}
FAILED = "docs/slice-07-2-2-live-v725-audit.json"
RETAINED_SHA = "213a7a1801f74a786fb76361c8aa4d0e5b0bc549ea451e4dac95667256a4cef3"
APPROVED_OFFLINE = "docs/slice-07-2-5-offline-candidate02.json"
CONSENT = {
    "review": ("review",),
    "assess": ("read-only",),
    "approve": ("architecture-owner",),
    "attempt": ("architecture-owner", "fixtures", "read-only"),
    "result-review": ("review",),
    "accept": ("architecture-owner", "read-only"),
}
KINDS = {
    "review": "audit-offline-review",
    "assess": "audit-retained-assessment",
    "approve": "audit-recovery-checkpoint",
    "attempt": "audit-recovery-attempt",
    "result-review": "audit-result-review",
    "accept": "audit-policy-acceptance",
}


def path_for(stage, tag):
    if not isinstance(tag, str) or not TAG.fullmatch(tag):
        raise ValueError("invalid-audit-recovery-tag")
    return ROOT / f"docs/slice-{SLICE}-{stage}-{tag}.json"


def approved_population():
    # Bind the actual candidate02 report via its independently reviewed manifest.
    manifest = ROOT / "docs/slice-07-2-5-source-review-manifest-candidate02.json"
    if digest(manifest) != "e2679fedf435aa714703a22209961815cc6390cf59787c258a1d9a15db4dd9c7":
        raise ValueError("candidate02-manifest-drift")
    approved = decode_json(manifest.read_bytes())["evidenceIncluded"][APPROVED_OFFLINE]
    return pinned(APPROVED_OFFLINE, approved)


def pinned(name, fingerprint):
    data = (ROOT / name).read_bytes()
    if hashlib.sha256(data).hexdigest() != fingerprint:
        raise ValueError("pinned-audit-evidence-drift")
    return decode_json(data)


def historical(prechange):
    reports = {name: pinned(name, sha) for name, sha in FROZEN.items()}
    failed = reports[FAILED]
    sources = failed["sources"]

    def historical_attribution(tag, current):
        if tag != "v725-accept" or current != sources:
            raise ValueError("unapproved-historical-attribution-anchor")
        filename = "docs/slice-07-2-5-live-v725-accept.json"
        record = reports[filename]
        validate_bound_acceptance(tag, record, sources, prechange)
        return ROOT / filename, record

    path, secret = handoff.predecessor(
        "v725-secret",
        "secret",
        sources,
        historical_attribution=historical_attribution,
    )
    before = capture_fields(secret)
    retained = capture_fields(failed)
    baseline = capture_fields(
        handoff.predecessor(failed["preflightTag"], "preflight", prechange["originalSources"])[1]
    )
    if (
        failed["passed"] is not False
        or failed["exitCode"] != 1
        or failed["fixtureAfterObservation"] != "captured"
        or failed.get("fixtureAfterFailure") is not None
        or failed["predecessor"] != {"tag": "v725-secret", "sha256": digest(path)}
        or failed["fixtureBefore"] != before
        or canonical_sha(retained) != RETAINED_SHA
    ):
        raise ValueError("unapproved-failed-audit-endpoint")
    check_retained(retained, retained, baseline, before)
    legacy_empty(retained)
    return failed, baseline, retained


def context_for(sources, offline_evidence, *, historical_stage10=False):
    prechange, current = verify_inputs()
    if sources != current and not (
        historical_stage10
        and canonical_sha(sources)
        == "31df85da7ed742e5f052811d5a861249f5a69288ef31f72635998d609a57a1d3"
        and digest(ROOT / "docs/slice-07-2-6-accept-v726-accept05.json")
        == "bccf1daabf01c3363901147de74f3f79aa8374e10954e8007493281b50f6726a"
    ):
        raise ValueError("audit-corrective-source-drift")
    failed, baseline, retained = historical(prechange)
    reviewed = handoff.rebind_offline(offline_evidence, sources, slice_name=SLICE)
    approved = approved_population()
    groups = partition(failed["testResult"]["ids"], failed["postgresqlIds"])
    if (
        [len(groups[k]) for k in ("offline", "canonical", "policy")] != [129, 66, 2]
        or not set(approved["offlineIds"]).issubset(reviewed["offlineIds"])
        or reviewed["postgresqlIds"] != approved["postgresqlIds"]
        or not set(groups["offline"]).issubset(reviewed["offlineIds"])
    ):
        raise ValueError("audit-recovery-population-drift")
    return (
        {
            **reviewed,
            "sources": sources,
            "correctiveSourceSha256": canonical_sha(sources),
            "candidate02Sources": failed["sources"],
            "originalSources": failed["originalSources"],
            "candidate11Sources": pinned(
                "docs/slice-07-2-5-live-v725-accept.json",
                FROZEN["docs/slice-07-2-5-live-v725-accept.json"],
            )["sources"],
            "frozenEvidence": FROZEN,
            "candidate04Transition": historical_bindings(),
            "failedStagePassed": False,
            "failedBeforeSha256": canonical_sha(failed["fixtureBefore"]),
            "retainedSha256": RETAINED_SHA,
            "populations": groups,
            "preflightTag": failed["preflightTag"],
            "verifiedTag": failed["verifiedTag"],
        },
        baseline,
        retained,
    )


def link(record):
    path = path_for(record["stage"], record["tag"])
    return {"tag": record["tag"], "sha256": digest(path)}


def bound(stage, ref, context):
    path = path_for(stage, ref["tag"])
    record = pinned(path.relative_to(ROOT).as_posix(), ref["sha256"])
    if (
        record["kind"] != KINDS[stage]
        or record["stage"] != stage
        or record["tag"] != ref["tag"]
        or record["passed"] is not True
        or record["exitCode"] != 0
        or record["consent"] != list(CONSENT[stage])
        or record["stage10Authorized"] is not False
        or any(record.get(k) != v for k, v in context.items())
    ):
        raise ValueError("unapproved-audit-recovery-record")
    if "companionSha256" in record:
        companion = path.with_name(path.stem + "-companion.json")
        if digest(companion) != record["companionSha256"]:
            raise ValueError("audit-recovery-companion-drift")
    return record


def exact_policy(capture, canonical):
    if capture["state"]["revision"] != handoff.AFTER or (
        not security_equivalent(capture["state"]["security"], canonical["state"]["security"])
    ):
        raise ValueError("isolated-policy-security-drift")


def verify_assessment(assessment, retained):
    if assessment["canonicalCapture"] != retained:
        raise ValueError("canonical-assessment-drift")
    exact_policy(assessment["isolatedBefore"], retained)


def verify_checkpoint(checkpoint, context, retained):
    assessment = bound("assess", checkpoint["assessment"], context)
    bound("review", assessment["review"], context)
    verify_assessment(assessment, retained)
    if checkpoint["isolatedIdentity"] != assessment["isolatedIdentity"] or checkpoint[
        "isolatedBeforeSha256"
    ] != canonical_sha(assessment["isolatedBefore"]):
        raise ValueError("isolated-checkpoint-binding-drift")
    return assessment


def verify_attempt(attempt, context, retained):
    checkpoint = bound("approve", attempt["checkpoint"], context)
    assessment = verify_checkpoint(checkpoint, context, retained)
    receipt = ROOT / f"docs/.slice0723-used-{checkpoint['assessment']['sha256']}/attempt.json"
    if (
        checkpoint["attemptTag"] != attempt["tag"]
        or checkpoint["componentTags"] != attempt["componentTags"]
        or assessment["isolatedIdentity"] != attempt["isolatedIdentity"]
        or assessment["isolatedBefore"] != attempt["isolatedBefore"]
        or attempt["fixtureBefore"] != retained
        or attempt["fixtureAfterObservation"] != "captured"
        or attempt.get("fixtureAfterFailure")
        or attempt["isolatedAfterObservation"] != "captured"
        or attempt.get("isolatedPreservationFailed")
        or decode_json(receipt.read_bytes())
        != {
            "assessmentSha256": checkpoint["assessment"]["sha256"],
            "checkpointSha256": attempt["checkpoint"]["sha256"],
            "tag": attempt["tag"],
        }
        or set(attempt["components"]) != set(context["populations"])
    ):
        raise ValueError("unapproved-audit-attempt-proof")
    for name, ids in context["populations"].items():
        component = attempt["components"][name]
        check_population(component, ids)
        if component.get("componentTag") != attempt["componentTags"][name] or (
            name == "policy" and component.get("targetIdentity") != assessment["isolatedIdentity"]
        ):
            raise ValueError("unapproved-audit-component-binding")
    canonical = capture_fields(attempt)
    check_retained(canonical, canonical, retained, retained)
    legacy_empty(canonical)
    after = attempt["isolatedAfter"]
    exact_policy(after, canonical)
    handoff.preservation(assessment["isolatedBefore"], after, legacy_rebuild=False)
    return canonical


def result_proof(review, context, retained):
    attempt = bound("attempt", review["attempt"], context)
    canonical = verify_attempt(attempt, context, retained)
    if canonical_sha(canonical) != review["canonicalAfterSha256"]:
        raise ValueError("audit-result-review-capture-drift")
    return attempt, canonical


def accepted_audit(tag, sources, *, historical_stage10=False):
    if historical_stage10 and tag != "v726-accept05":
        raise ValueError("unapproved-historical-stage09")
    path = path_for("accept", tag)
    data = decode_json(path.read_bytes())
    context, _, retained = context_for(
        sources, data["offlineEvidence"], historical_stage10=historical_stage10
    )
    accepted = bound("accept", {"tag": tag, "sha256": digest(path)}, context)
    review = bound("result-review", accepted["resultReview"], context)
    attempt, canonical = result_proof(review, context, retained)
    if (
        accepted["auditPolicyAccepted"] is not True
        or capture_fields(accepted) != canonical
        or accepted["observedSha256"] != canonical_sha(canonical)
        or accepted["isolatedIdentity"] != attempt["isolatedIdentity"]
        or accepted["isolatedAfter"] != attempt["isolatedAfter"]
    ):
        raise ValueError("unapproved-audit-acceptance")
    return path, accepted


def dispatch(args, result, scratch, companion):
    authorize(args)
    _, sources = verify_inputs()
    if args.reviewed_source_sha != canonical_sha(sources):
        raise ValueError("independently-reviewed-source-digest-required")
    reviewed = handoff.offline_review(args, sources, slice_name=SLICE)
    context, baseline, retained = context_for(sources, reviewed["offlineEvidence"])
    result.update(context)
    stage = args.stage
    if stage == "review":
        return
    previous_stage = {
        "assess": "review",
        "approve": "assess",
        "attempt": "approve",
        "result-review": "attempt",
        "accept": "result-review",
    }[stage]
    prior = bound(previous_stage, {"tag": args.previous, "sha256": args.previous_sha}, context)
    if stage == "assess":
        target = load_target(args.policy_config)
        canonical, isolated = handoff.read_database(handoff.AFTER), read_policy(target)
        result.update(
            review=link(prior),
            canonicalCapture=canonical,
            isolatedIdentity=target.identity,
            isolatedBefore=isolated,
        )
        verify_assessment(result, retained)
    elif stage == "approve":
        bound("review", prior["review"], context)
        verify_assessment(prior, retained)
        if (ROOT / f"docs/.slice0723-used-{args.previous_sha}").exists():
            raise ValueError("audit-assessment-already-consumed")
        if path_for("attempt", args.attempt_tag).exists():
            raise ValueError("audit-attempt-tag-already-used")
        result.update(
            assessment=link(prior),
            attemptTag=args.attempt_tag,
            componentTags={name: f"{args.attempt_tag}:{name}" for name in context["populations"]},
            isolatedIdentity=prior["isolatedIdentity"],
            isolatedBeforeSha256=canonical_sha(prior["isolatedBefore"]),
        )
    elif stage == "attempt":
        assessment = verify_checkpoint(prior, context, retained)
        if prior["attemptTag"] != args.tag:
            raise ValueError("audit-attempt-tag-mismatch")
        target = load_target(args.policy_config)
        if target.identity != assessment["isolatedIdentity"]:
            raise ValueError("audit-attempt-target-mismatch")
        consume(prior["assessment"]["sha256"], args.previous_sha, args.tag)
        result.update(checkpoint=link(prior), componentTags=prior["componentTags"])
        handoff.fixture_stage(
            "audit-policy",
            {**retained, **reviewed},
            baseline,
            retained,
            result,
            scratch,
            companion,
            test_executor=partial(
                execute,
                target=target,
                policy_before=assessment["isolatedBefore"],
                plans=context["populations"],
            ),
        )
        verify_attempt(result, context, retained)
    elif stage == "result-review":
        canonical = verify_attempt(prior, context, retained)
        result.update(attempt=link(prior), canonicalAfterSha256=canonical_sha(canonical))
    else:
        attempt, canonical = result_proof(prior, context, retained)
        observed = handoff.read_database(handoff.AFTER)
        check_retained(canonical, observed, baseline, retained)
        legacy_empty(observed)
        result.update(
            observed,
            resultReview=link(prior),
            observedSha256=canonical_sha(observed),
            auditPolicyAccepted=True,
            isolatedIdentity=attempt["isolatedIdentity"],
            isolatedAfter=attempt["isolatedAfter"],
        )


def authorize(args):
    granted = sorted(
        flag
        for flag in {f for flags in CONSENT.values() for f in flags}
        if getattr(args, "authorize_" + flag.replace("-", "_"))
    )
    if (
        granted != list(CONSENT[args.stage])
        or (args.stage != "review") != (args.previous is not None)
        or (args.stage != "review") != (args.previous_sha is not None)
        or (args.stage in {"assess", "attempt"}) != (args.policy_config is not None)
        or (args.stage == "approve") != (args.attempt_tag is not None)
        or any(
            v is not None and not TAG.fullmatch(v)
            for v in (args.tag, args.previous, args.attempt_tag)
        )
        or any(
            v is not None and not re.fullmatch(r"[a-f0-9]{64}", v)
            for v in (args.reviewed_source_sha, args.previous_sha)
        )
    ):
        raise ValueError("unexpected-audit-recovery-authorization-or-binding")


def parse():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=CONSENT, required=True)
    parser.add_argument("--tag", required=True)
    parser.add_argument("--reviewed-source-sha", required=True)
    parser.add_argument("--previous")
    parser.add_argument("--previous-sha")
    parser.add_argument("--attempt-tag")
    parser.add_argument("--policy-config")
    for name in ("offline", "quality", "foundation"):
        parser.add_argument(f"--{name}-tag", required=True)
    for flag in sorted({flag for flags in CONSENT.values() for flag in flags}):
        parser.add_argument(f"--authorize-{flag}", action="store_true")
    args = parser.parse_args()
    try:
        authorize(args)
    except ValueError as error:
        parser.error(str(error))
    return args


def main():
    args = parse()
    path = path_for(args.stage, args.tag)
    companion = path.with_name(path.stem + "-companion.json")
    interlock = ROOT / "docs/.slice0722-owner"
    interlock.mkdir()
    try:
        with reserve(path, companion), TemporaryDirectory(dir=ROOT / "docs") as folder:
            result = {
                "kind": KINDS[args.stage],
                "stage": args.stage,
                "tag": args.tag,
                "consent": list(CONSENT[args.stage]),
                "stage10Authorized": False,
                "auditPolicyAccepted": False,
                "passed": False,
            }
            try:
                dispatch(args, result, Path(folder), companion)
                if verify_inputs()[1] != result["sources"]:
                    raise ValueError("audit-recovery-source-drift")
                result["passed"] = True
            except Exception as error:
                result["failureCategory"] = type(error).__name__
                result["auditPolicyAccepted"] = False
            if companion.is_file():
                result["companionSha256"] = digest(companion)
            result["exitCode"] = int(not result["passed"])
            publish_json(path, result)
            print(f"{path.relative_to(ROOT)} exit={result['exitCode']}")
            return result["exitCode"]
    finally:
        interlock.rmdir()


if __name__ == "__main__":
    sys.exit(main())

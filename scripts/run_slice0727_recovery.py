"""Bounded Stage 10 recovery: explicit historical disposition, strict subsequent preservation."""

import argparse
import re
from collections import Counter
from functools import partial
from pathlib import Path
from tempfile import TemporaryDirectory

import run_slice072_handoff as handoff
import run_slice0726_recovery as audit
from audit_lease_evidence import decode_json, publish_json, reserve
from run_slice071_handoff import TAG
from run_slice0723_offline import ROOT, digest, verify_inputs
from run_slice0723_recovery import canonical_sha, capture_fields
from slice0726_execution import POLICY_IDS, check_population, execute, partition
from slice0726_function_acl import security_equivalent
from slice0726_target import load_target, read_policy

SLICE = "07-2-7"
FAILED = "docs/slice-07-2-2-live-v726-pg05.json"
FAILED_SHA = "da66431d43c423b8de3fbcedf7c92e69ebd632092194cdac0d43dceb8f36bb2e"
CANONICAL = "ecf6eefcd8978e6d01790af7ff95af9bf60275dbe935003b0f8bacce035cbdb4"
ISOLATED = "c50535e291292760bb2840c89856b404ac4e0463957e27482aac7a6b5f363a33"
CANDIDATE01_OFFLINE = "docs/slice-07-2-7-offline-candidate01-final.json"
CANDIDATE01_OFFLINE_SHA = "45c5f23954775fe92e6aefc1fb70ea9648bbabf4b0bb113dcbace6a702eba865"
MISSING = {"511eae529f2a899f861f385077ecf3c4f44dc68b572bcba5d24860bbddccfcea": 1}
ADDED = dict.fromkeys(
    (
        "13754233626a12eca9b96093cf39a848baac16a767e6fe24061324abc21886c3",
        "6aa31f5aab1c06d3c1e9a2af1ff7c84354db25e0602cec5a006d5db541fe0adc",
        "e4505ec4ba3a1a15058100e720bd39118557030bf626a80e8262b4da686fde80",
    ),
    1,
)
CONSENT = {
    "review": ("review",),
    "assess": ("read-only",),
    "dispose": ("architecture-owner",),
    "approve": ("architecture-owner",),
    "attempt": ("architecture-owner", "fixtures", "legacy-fixture-rebuild", "read-only"),
    "repeat": ("architecture-owner", "fixtures", "read-only"),
    "result-review": ("review",),
    "accept": ("architecture-owner", "read-only"),
}
STAGES = tuple(CONSENT)
KINDS = {stage: "stage10-" + stage for stage in STAGES}
KINDS["dispose"] = "stage10-historical-discrepancy-disposition"
KINDS["accept"] = "postgresql-recovery-acceptance"
AUTHORIZATION_FLAGS = tuple(sorted({flag for profile in CONSENT.values() for flag in profile}))


def path_for(stage, tag):
    if not isinstance(tag, str) or not TAG.fullmatch(tag):
        raise ValueError("invalid-stage10-tag")
    return ROOT / f"docs/slice-{SLICE}-{stage}-{tag}.json"


def historical():
    if digest(ROOT / "docs/slice-07-2-6-source-review-candidate05.zip") != (
        "e49379a4ed5b1c3157b7b32c03ed716b2705726b62c6d9c70f2db39b5c8bac13"
    ):
        raise ValueError("candidate05-historical-archive-drift")
    failed = audit.pinned(FAILED, FAILED_SHA)
    if canonical_sha(failed["sources"]) != (
        "31df85da7ed742e5f052811d5a861249f5a69288ef31f72635998d609a57a1d3"
    ):
        raise ValueError("unapproved-stage10-historical-sources")
    path, accepted = audit.accepted_audit(
        "v726-accept05", failed["sources"], historical_stage10=True
    )
    canonical, isolated = capture_fields(failed), failed["isolatedAfter"]
    groups = partition(failed["postgresqlIds"], failed["postgresqlIds"])
    if (
        failed["passed"] is not False
        or failed["exitCode"] != 1
        or failed["isolatedPreservationFailed"] is not True
        or failed["testRunCompleted"] is not False
        or failed["fixtureAfterObservation"] != "captured"
        or failed["isolatedAfterObservation"] != "captured"
        or failed.get("fixtureAfterFailure")
        or failed["predecessor"]
        != {
            "tag": "v726-accept05",
            "sha256": digest(path),
            "auditAcceptance": True,
        }
        or failed["fixtureBefore"] != capture_fields(accepted)
        or failed["isolatedBefore"] != accepted["isolatedAfter"]
        or canonical_sha(canonical) != CANONICAL
        or canonical_sha(isolated) != ISOLATED
        or len(groups["canonical"]) != 212
        or len(groups["policy"]) != 2
        or set(failed["components"]) != set(groups)
    ):
        raise ValueError("unapproved-stage10-historical-endpoints")
    for name, ids in groups.items():
        check_population(failed["components"][name], ids)
    handoff.preservation(failed["fixtureBefore"], canonical, legacy_rebuild=True)
    before = failed["isolatedBefore"]
    for value, prior in ((canonical, failed["fixtureBefore"]), (isolated, before)):
        if value["state"]["revision"] != handoff.AFTER or not security_equivalent(
            value["state"]["security"], prior["state"]["security"]
        ):
            raise ValueError("historical-stage10-catalog-drift")
    if set(before["rowCommitments"]) != set(isolated["rowCommitments"]):
        raise ValueError("historical-stage10-table-drift")
    for table, rows in before["rowCommitments"].items():
        if table != "identity.throttles" and Counter(rows) - Counter(
            isolated["rowCommitments"][table]
        ):
            raise ValueError("unapproved-additional-historical-loss")
    if Counter(before["v2AuditCommitments"]) - Counter(isolated["v2AuditCommitments"]) or tuple(
        isolated["state"]["sequence"]
    ) < tuple(before["state"]["sequence"]):
        raise ValueError("historical-stage10-audit-loss")
    old = Counter(before["rowCommitments"]["identity.throttles"])
    new = Counter(isolated["rowCommitments"]["identity.throttles"])
    if dict(old - new) != MISSING or dict(new - old) != ADDED:
        raise ValueError("historical-discrepancy-drift")
    return (
        failed,
        canonical,
        isolated,
        {
            "originalStage10Sha256": FAILED_SHA,
            "missing": MISSING,
            "added": ADDED,
            "canonicalAfterSha256": CANONICAL,
            "isolatedAfterSha256": ISOLATED,
            "attribution": "unresolved",
            "originalPreservationPassed": False,
        },
    )


def candidate01_population():
    report = audit.pinned(CANDIDATE01_OFFLINE, CANDIDATE01_OFFLINE_SHA)
    return {key: report[key] for key in ("offlineIds", "postgresqlIds")}


def context_for(sources, evidence):
    if verify_inputs()[1] != sources:
        raise ValueError("stage10-current-source-drift")
    old, canonical, isolated, discrepancy = historical()
    reviewed = handoff.rebind_offline(evidence, sources, slice_name=SLICE)
    candidate01 = candidate01_population()
    if (
        not set(candidate01["offlineIds"]).issubset(reviewed["offlineIds"])
        or reviewed["postgresqlIds"] != candidate01["postgresqlIds"]
    ):
        raise ValueError("stage10-population-drift")
    return (
        {
            **reviewed,
            "sources": sources,
            "correctiveSourceSha256": canonical_sha(sources),
            "historicalSources": old["sources"],
            "historicalDiscrepancy": discrepancy,
            "candidate05ArchiveSha256": (
                "e49379a4ed5b1c3157b7b32c03ed716b2705726b62c6d9c70f2db39b5c8bac13"
            ),
            "originalSources": old["originalSources"],
            "preflightTag": old["preflightTag"],
            "verifiedTag": old["verifiedTag"],
            "isolatedIdentity": old["isolatedIdentity"],
        },
        canonical,
        isolated,
    )


def ref(record):
    return {"tag": record["tag"], "sha256": digest(path_for(record["stage"], record["tag"]))}


def bound(stage, link, context):
    path = path_for(stage, link["tag"])
    record = audit.pinned(path.relative_to(ROOT).as_posix(), link["sha256"])
    if (
        record["kind"] != KINDS[stage]
        or record["stage"] != stage
        or record["tag"] != link["tag"]
        or record["passed"] is not True
        or record["exitCode"] != 0
        or record["consent"] != list(CONSENT[stage])
        or record["stage11Authorized"] is not False
        or any(record.get(k) != v for k, v in context.items())
    ):
        raise ValueError("unapproved-stage10-record")
    if (
        "companionSha256" in record
        and digest(path.with_name(path.stem + "-companion.json")) != record["companionSha256"]
    ):
        raise ValueError("stage10-companion-drift")
    return record


def assessment_chain(disposition, context, canonical, isolated):
    assessment = bound("assess", disposition["assessment"], context)
    bound("review", assessment["review"], context)
    if (
        assessment["canonicalCapture"] != canonical
        or assessment["isolatedCapture"] != isolated
        or disposition["unresolvedAttributionAccepted"] is not True
        or disposition["disposition"] != "accept-exact-historical-discrepancy-only"
    ):
        raise ValueError("unapproved-stage10-disposition")
    return assessment


def checkpoint_chain(checkpoint, context, canonical, isolated):
    disposition = bound("dispose", checkpoint["dispositionRecord"], context)
    assessment_chain(disposition, context, canonical, isolated)


def receipt_path(checkpoint):
    return ROOT / f"docs/.slice0727-used-{checkpoint['sha256']}"


def check_receipt(checkpoint, attempt_tag, repeat_tag):
    expected = {"checkpoint": checkpoint, "attemptTag": attempt_tag, "repeatTag": repeat_tag}
    if decode_json((receipt_path(checkpoint) / "attempt.json").read_bytes()) != expected:
        raise ValueError("stage10-consumption-binding-drift")


def execution_proof(attempt, context, canonical, isolated, *, repeat=False):
    stage = "repeat" if repeat else "attempt"
    if attempt["consent"] != list(CONSENT[stage]):
        raise ValueError("unapproved-stage10-execution-consent")
    checkpoint = bound("approve", attempt["checkpoint"], context)
    checkpoint_chain(checkpoint, context, canonical, isolated)
    check_receipt(attempt["checkpoint"], checkpoint["attemptTag"], checkpoint["repeatTag"])
    parent = {
        **canonical,
        "isolatedIdentity": context["isolatedIdentity"],
        "isolatedAfter": isolated,
    }
    expected_tag = checkpoint["attemptTag"]
    if repeat:
        original = bound("attempt", attempt["firstAttempt"], context)
        if original["checkpoint"] != attempt["checkpoint"]:
            raise ValueError("stage10-repeat-checkpoint-drift")
        execution_proof(original, context, canonical, isolated)
        parent = original
        expected_tag = checkpoint["repeatTag"]
        receipt = receipt_path(attempt["checkpoint"]) / "repeat.json"
        if decode_json(receipt.read_bytes()) != {
            "firstAttempt": attempt["firstAttempt"],
            "repeatTag": expected_tag,
        }:
            raise ValueError("stage10-repeat-consumption-drift")
    if attempt["tag"] != expected_tag:
        raise ValueError("stage10-attempt-tag-drift")
    for name in ("offline", "canonical", "policy"):
        expected_component = f"{expected_tag}:{name}"
        if attempt["componentTags"][name] != expected_component or (
            attempt["components"][name].get("componentTag") != expected_component
        ):
            raise ValueError("stage10-component-tag-drift")
    pg = sorted(POLICY_IDS) if repeat else context["postgresqlIds"]
    reviewed = {**attempt, "postgresqlIds": pg}
    from slice0726_execution import verify_regression

    if repeat and capture_fields(attempt) != capture_fields(parent):
        raise ValueError("policy-repeat-mutated-canonical-target")
    verify_regression("postgresql", reviewed, parent)
    if any(
        value["state"]["revision"] != handoff.AFTER
        for value in (capture_fields(attempt), attempt["isolatedAfter"])
    ):
        raise ValueError("stage10-execution-revision-drift")
    if attempt["testRunCompleted"] is not True:
        raise ValueError("stage10-incomplete-execution")
    return capture_fields(attempt), attempt["isolatedAfter"]


def result_chain(review, context, canonical, isolated):
    repeat = bound("repeat", review["repeat"], context)
    endpoints = execution_proof(repeat, context, canonical, isolated, repeat=True)
    if review["canonicalAfterSha256"] != canonical_sha(endpoints[0]) or (
        review["isolatedAfterSha256"] != canonical_sha(endpoints[1])
    ):
        raise ValueError("stage10-result-capture-drift")
    return repeat, endpoints


def accepted_postgresql(tag, sources):
    path = path_for("accept", tag)
    record = decode_json(path.read_bytes())
    context, canonical, isolated = context_for(sources, record["offlineEvidence"])
    accepted = bound("accept", {"tag": tag, "sha256": digest(path)}, context)
    review = bound("result-review", accepted["resultReview"], context)
    repeat, endpoints = result_chain(review, context, canonical, isolated)
    if (
        accepted["postgresqlRecoveryAccepted"] is not True
        or capture_fields(accepted) != endpoints[0]
        or accepted["isolatedAfter"] != endpoints[1]
        or accepted["repeatabilityProven"] is not True
    ):
        raise ValueError("unapproved-stage10-acceptance")
    return path, accepted


def authorize(args):
    granted = tuple(
        f for f in AUTHORIZATION_FLAGS if getattr(args, "authorize_" + f.replace("-", "_"), False)
    )
    if (
        granted != CONSENT[args.stage]
        or (args.stage != "review") != (args.previous is not None)
        or (args.stage != "review") != (args.previous_sha is not None)
        or (args.stage in {"assess", "attempt", "repeat", "accept"})
        != (args.policy_config is not None)
        or (args.stage == "approve") != (args.attempt_tag is not None)
        or (args.stage == "approve") != (args.repeat_tag is not None)
        or args.accept_unresolved_attribution != (args.stage == "dispose")
        or any(
            v is not None and not TAG.fullmatch(v)
            for v in (args.tag, args.previous, args.attempt_tag, args.repeat_tag)
        )
        or any(
            v is not None and not re.fullmatch(r"[a-f0-9]{64}", v)
            for v in (args.reviewed_source_sha, args.previous_sha)
        )
    ):
        raise ValueError("unexpected-stage10-authority-or-binding")
    return granted


def run_policy_repeat(parent_c, parent_p, target, reviewed, result, scratch, companion):
    # The full-attempt proof has already checked preservation against the historical
    # endpoint. Here the canonical target is read-only and has no rebuild authorization.
    before = handoff.read_database(handoff.AFTER)
    result["fixtureBefore"] = before
    if before != parent_c:
        raise ValueError("policy-repeat-canonical-predecessor-drift")
    preserved = handoff.preservation(parent_c, before, legacy_rebuild=False)
    result["fixtureBeforePreservation"] = {"baseline": preserved, "predecessor": preserved}
    result["testRunStarted"] = False
    try:
        execute(
            "postgresql",
            reviewed,
            scratch,
            companion,
            result,
            target=target,
            policy_before=parent_p,
            only_policy=True,
        )
    finally:
        if result["testRunStarted"]:
            handoff.observe_fixture_after("repeat", parent_c, before, result)
            if result["fixtureAfterObservation"] == "captured" and capture_fields(result) != before:
                result.setdefault("fixtureAfterFailure", "policy-repeat-mutated-canonical-target")
    if result.get("fixtureAfterFailure") or result.get("fixtureAfterObservation") != "captured":
        raise ValueError("policy-repeat-canonical-after-unverified")


def dispatch(args, result, scratch, companion):
    consent = authorize(args)
    result["consent"] = list(consent)
    _, sources = verify_inputs()
    if args.reviewed_source_sha != canonical_sha(sources):
        raise ValueError("independently-reviewed-source-digest-required")
    reviewed = handoff.offline_review(args, sources, slice_name=SLICE)
    context, canonical, isolated = context_for(sources, reviewed["offlineEvidence"])
    result.update(context)
    stage = args.stage
    if stage == "review":
        return
    prior_stage = STAGES[STAGES.index(stage) - 1]
    prior = bound(prior_stage, {"tag": args.previous, "sha256": args.previous_sha}, context)
    if stage == "assess":
        result["postgresqlAccessed"] = True
        target = load_target(args.policy_config)
        c, p = handoff.read_database(handoff.AFTER), read_policy(target)
        if target.identity != context["isolatedIdentity"] or c != canonical or p != isolated:
            raise ValueError("stage10-retained-target-drift")
        result.update(review=ref(prior), canonicalCapture=c, isolatedCapture=p)
    elif stage == "dispose":
        bound("review", prior["review"], context)
        if prior["canonicalCapture"] != canonical or prior["isolatedCapture"] != isolated:
            raise ValueError("stage10-assessment-drift")
        result.update(
            assessment=ref(prior),
            unresolvedAttributionAccepted=True,
            disposition="accept-exact-historical-discrepancy-only",
        )
    elif stage == "approve":
        assessment_chain(prior, context, canonical, isolated)
        if args.attempt_tag == args.repeat_tag or any(
            path_for(s, t).exists()
            for s, t in (("attempt", args.attempt_tag), ("repeat", args.repeat_tag))
        ):
            raise ValueError("stage10-execution-tag-already-used")
        if (ROOT / f"docs/.slice0727-disposition-{args.previous_sha}").exists():
            raise ValueError("stage10-disposition-already-consumed")
        result.update(
            dispositionRecord=ref(prior),
            attemptTag=args.attempt_tag,
            repeatTag=args.repeat_tag,
            componentTags={
                n: f"{args.attempt_tag}:{n}" for n in ("offline", "canonical", "policy")
            },
        )
    elif stage in {"attempt", "repeat"}:
        result["postgresqlAccessed"] = True
        checkpoint_ref = ref(prior) if stage == "attempt" else prior["checkpoint"]
        checkpoint = prior if stage == "attempt" else bound("approve", checkpoint_ref, context)
        checkpoint_chain(checkpoint, context, canonical, isolated)
        expected = checkpoint["attemptTag"] if stage == "attempt" else checkpoint["repeatTag"]
        if args.tag != expected:
            raise ValueError("stage10-preapproved-tag-required")
        parent_c, parent_p = canonical, isolated
        if stage == "repeat":
            parent_c, parent_p = execution_proof(prior, context, canonical, isolated)
        target = load_target(args.policy_config)
        if target.identity != context["isolatedIdentity"]:
            raise ValueError("stage10-target-substitution")
        if stage == "attempt":
            (
                ROOT / f"docs/.slice0727-disposition-{checkpoint['dispositionRecord']['sha256']}"
            ).mkdir()
            directory = receipt_path(checkpoint_ref)
            directory.mkdir()
            publish_json(
                directory / "attempt.json",
                {
                    "checkpoint": checkpoint_ref,
                    "attemptTag": checkpoint["attemptTag"],
                    "repeatTag": checkpoint["repeatTag"],
                },
            )
        else:
            check_receipt(checkpoint_ref, checkpoint["attemptTag"], checkpoint["repeatTag"])
            receipt = receipt_path(checkpoint_ref) / "repeat.json"
            with reserve(receipt):
                publish_json(receipt, {"firstAttempt": ref(prior), "repeatTag": args.tag})
            result["firstAttempt"] = ref(prior)
        result.update(
            checkpoint=checkpoint_ref,
            componentTags={n: f"{args.tag}:{n}" for n in ("offline", "canonical", "policy")},
        )
        if stage == "repeat":
            run_policy_repeat(parent_c, parent_p, target, reviewed, result, scratch, companion)
        else:
            handoff.fixture_stage(
                "postgresql",
                {**canonical, **reviewed},
                canonical,
                canonical,
                result,
                scratch,
                companion,
                test_executor=partial(execute, target=target, policy_before=isolated),
            )
        execution_proof(result, context, canonical, isolated, repeat=stage == "repeat")
    elif stage == "result-review":
        c, p = execution_proof(prior, context, canonical, isolated, repeat=True)
        result.update(
            repeat=ref(prior),
            canonicalAfterSha256=canonical_sha(c),
            isolatedAfterSha256=canonical_sha(p),
        )
    else:
        result["postgresqlAccessed"] = True
        repeat, (c, p) = result_chain(prior, context, canonical, isolated)
        target = load_target(args.policy_config)
        if (
            target.identity != context["isolatedIdentity"]
            or handoff.read_database(handoff.AFTER) != c
            or read_policy(target) != p
        ):
            raise ValueError("stage10-final-endpoint-drift")
        result.update(
            c,
            isolatedAfter=p,
            resultReview=ref(prior),
            postgresqlRecoveryAccepted=True,
            repeatabilityProven=True,
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=STAGES, required=True)
    for name in ("tag", "reviewed-source-sha", "offline-tag", "quality-tag", "foundation-tag"):
        parser.add_argument("--" + name, required=True)
    for name in ("previous", "previous-sha", "policy-config", "attempt-tag", "repeat-tag"):
        parser.add_argument("--" + name)
    for flag in AUTHORIZATION_FLAGS:
        parser.add_argument("--authorize-" + flag, action="store_true")
    parser.add_argument("--accept-unresolved-attribution", action="store_true")
    args = parser.parse_args()
    authorize(args)
    output = path_for(args.stage, args.tag)
    companion = output.with_name(output.stem + "-companion.json")
    lock = ROOT / "docs/.slice0722-owner"
    lock.mkdir()
    try:
        with reserve(output, companion), TemporaryDirectory(dir=ROOT / "docs") as folder:
            result = {
                "kind": KINDS[args.stage],
                "stage": args.stage,
                "tag": args.tag,
                "consent": list(CONSENT[args.stage]),
                "stage11Authorized": False,
                "passed": False,
                "postgresqlAccessed": False,
                "postgresqlTestsExecuted": False,
                "migrationExecuted": False,
                "productionExecuted": False,
                "fixtureExecutionAuthorized": args.stage in {"attempt", "repeat"},
            }
            try:
                dispatch(args, result, Path(folder), companion)
                if verify_inputs()[1] != result["sources"]:
                    raise ValueError("stage10-source-drift")
                result["passed"] = True
            except Exception as error:
                result["failureCategory"] = type(error).__name__
                result["postgresqlRecoveryAccepted"] = False
            if companion.is_file():
                result["companionSha256"] = digest(companion)
            result["exitCode"] = int(not result["passed"])
            publish_json(output, result)
            print(f"{output.relative_to(ROOT)} exit={result['exitCode']}")
            return result["exitCode"]
    finally:
        lock.rmdir()


if __name__ == "__main__":
    import sys

    sys.exit(main())

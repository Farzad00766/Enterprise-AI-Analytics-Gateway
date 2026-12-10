"""User-operated, read-only Slice 06.4 preflight. No migration or fixture stage exists here."""

import argparse
import json
import re
from typing import Any

from audit_integrity_evidence import require_reviewed_hardening
from audit_integrity_inspection import historical, seed_projection
from audit_lease_evidence import publish_json, reserve
from audit_lease_validation import inspect
from audit_validation import ROOT, load_config
from eaag_persistence.configuration import MARKER, TestDatabase, verify_target
from run_slice064_offline import history, prior_partial, sources
from sqlalchemy import text


def preflight_state() -> dict[str, Any]:
    data = load_config()
    target = TestDatabase(data["migrator"], MARKER)
    if target.parsed().port != 55432 or target.parsed().username != "eaag_s02_migrator":
        raise ValueError("unexpected-isolated-preflight-target")
    engine = target.engine()
    try:
        verify_target(engine, "eaag_s02_migrator")
        with engine.connect() as c:
            c.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"))
            c.execute(text("SET LOCAL statement_timeout='30s'"))
            c.execute(text("SET LOCAL lock_timeout='5s'"))
            state = inspect(c, "s063_001")
            seed = seed_projection(c, actual=False)
        # Use the exact independent historical baseline; an unexplained difference requires review.
        if state != historical():
            raise ValueError("preflight-state-differs-from-reviewed-ver03")
        return {**state, "expectedIntegritySeed": seed}
    finally:
        engine.dispose()


def run(tags: dict[str, str]) -> dict[str, Any]:
    history()
    source_map = sources()
    _, _, prior = prior_partial()
    bindings = require_reviewed_hardening(ROOT, source_map, prior, tags)
    before = preflight_state()
    after = preflight_state()
    if before != after:
        raise ValueError("preflight-state-changed")
    history()
    if (sources() != source_map or prior_partial()[2] != prior
        or require_reviewed_hardening(ROOT, source_map, prior, tags) != bindings):
        raise ValueError("preflight-source-or-evidence-changed")
    return {"before": before, "after": after, "sources": source_map,
            "reviewedEvidenceSha256": bindings}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tag", required=True)
    parser.add_argument("--offline", required=True)
    parser.add_argument("--discovery", required=True)
    parser.add_argument("--foundation", required=True)
    parser.add_argument("--authorize-read-only", action="store_true", required=True)
    args = parser.parse_args()
    tags = {s: getattr(args, s) for s in ("offline", "discovery", "foundation")}
    if any(re.fullmatch(r"[a-z][a-z0-9-]{0,40}", tag) is None for tag in [args.tag, *tags.values()]):
        parser.error("Canonical evidence tags required")
    output = ROOT / f"docs/slice-06-4-user-preflight-{args.tag}.json"
    with reserve(output):
        result: dict[str, Any] = {"stage": "preflight", "tag": args.tag, "passed": False,
            "outcome": "stage-not-completed", "postgresqlTestsExecuted": False,
            "migrationExecuted": False, "fixturesCreated": False, "reviewedTags": tags}
        try:
            result.update(run(tags))
            result.update(passed=True, outcome="read-only-preflight-verified")
        except Exception as exc:
            # Exception messages from drivers or arbitrary sources may contain secrets.
            result["failureCategory"] = type(exc).__name__
            # Only known constant diagnostic codes are emitted for explicit validation failures.
            if type(exc) is ValueError and exc.args and type(exc.args[0]) is str and exc.args[0] in {
                "preflight-state-differs-from-reviewed-ver03", "preflight-state-changed",
                "preflight-source-or-evidence-changed", "unexpected-isolated-preflight-target",
                "hardening-stage-source-or-evidence-mismatch", "hardening-source-binding-mismatch",
                "patch2-evidence-digest-mismatch", "hardening-regression-incomplete",
            }:
                result["failureCode"] = exc.args[0]
        result["exitCode"] = int(result["passed"] is not True)
        publish_json(output, result)
        print(json.dumps({k: result[k] for k in ("stage", "tag", "passed", "outcome", "exitCode")}))
        return result["exitCode"]


if __name__ == "__main__":
    raise SystemExit(main())

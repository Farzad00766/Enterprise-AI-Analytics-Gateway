# FP005-S06 evidence-bound validation resume contract

Status: **IMPLEMENTED_PENDING_OWNER_PLAN_APPROVAL** (S06-AD-053/064). No
unconditional skip exists; execution requires an exact approved plan SHA256 and
H04 product/migration/audit/reader/writer changes (including `fp005_008` and
platform history/Identity/Management/verifier changes) classify as red and
require full `FULL_SECURITY_A_C_REQUIRED`; historical SECURITY/A/C evidence
remains regression history and is never relabeled as fp005_008 execution.
R01 bootstrap/preflight tooling paths are classified as validation tooling only;
the original H04 Owner attempt on `57c1092a...` failed before `fp005_008` and
produced no successful H04 product evidence, so resume cannot skip H04 product
validation and `FULL_SECURITY_A_C_REQUIRED` remains in force.
any mismatch falls back to full `SECURITY -> A -> C`.

## Implemented Owner stages

- `--stage PLAN` verifies prior snapshot/manifest/evidence files, stage
  identity, successful gate records, lab/cluster/ledger, Audit/outbox
  preservation, fixture manifest absence, protected/exclusion/self-binding
  contracts and current candidate hashes. It writes
  `resume-plan-results.json` with plan SHA256 and delta/gate impact.
- `--stage RESUME --plan-file ... --approve-plan-sha256 <planSha256>
  --expected-ledger fp005_007` recomputes the plan, requires exact Owner
  approval, verifies live lab identity and source integrity before/after,
  executes only planned affected/unexecuted gates, stops on first failure and
  writes `stage-resume-results.json` separating reused historical evidence
  from newly executed gates. It never issues acceptance.

The plan classification is fail-closed: product source, domain/application,
persistence/security implementation, migrations, security/capability tests,
validator configuration, dependency manifests, historical evidence modification,
removed paths or unknown dependencies require full `SECURITY -> A -> C`.
Approved validation-tooling paths affect focused-source, Ruff, architecture and
source-integrity gates; the retained default lab profile/config remains pinned
and tested so retained-lab environment semantics are not changed.

## Why a bounded proposal is possible

The candidate manifest now preserves a hash-verified prior candidate snapshot
(`docs/fp005-s06-final-validation-starting-candidate.json`, SHA256
`5a10fc9f02955eca2dbb07ff691b7754e04172b33c381c455a59692c2a85e41f`). The
proposal-only planner `scripts/fp005_validation_resume.py` can compare that
snapshot with the current manifest and fail closed unless every old-to-new path
delta is allowlisted tooling/documentation/test-harness material.

## Contract

1. Bind prior evidence to its original candidate SHA256; verify prior manifest
   snapshot SHA256 and current detached manifest SHA256.
2. Verify protected/exclusion binding groups are byte-identical between prior
   and current manifests, with no removed paths.
3. Compute exact old-to-new path/hash delta. Any change or addition affecting
   product source, migrations, security/eng-lab tests, runtime/audit contracts,
   dependencies or validator inputs requires full `SECURITY -> A -> C`.
4. Verify Owner-supplied prior evidence files parse, bind to the prior candidate
   SHA256, and record their local SHA256 provenance. This is local integrity
   binding, not external cryptographic attestation.
5. Identify affected gates from the proven tooling delta and always include
   `foundation`, `pip-check`, `migration-graph` and `source-integrity`; Ruff,
   focused source, offline regression and architecture are added when their
   inputs changed.
6. Preserve explicit separation between reused historical evidence and newly
   executed gates. Historical results are never relabeled as new execution and
   reusable Stage A/C evidence does not become formal acceptance by itself.
7. Any mismatch, missing snapshot, unexpected path, or unknown gate fails
   closed to full `SECURITY -> A -> C`.

## Current tooling-only increment eligibility

The planner is expected to report `RESUME_PROPOSAL_READY_FOR_OWNER_APPROVAL`
for this increment only if it proves unchanged product source, migrations,
security tests, runtime contracts, dependencies and validator code. It remains
ineligible for formal acceptance until the Owner approves the resume contract
and explicitly accepts the recorded reused evidence and new gate outputs.

Plan generation does not execute gates; RESUME executes only the approved plan.
No unconditional skip, automatic acceptance, or candidate integrity bypass
exists. Prior evidence integrity is local SHA256 plus candidate binding, not
external cryptographic attestation.

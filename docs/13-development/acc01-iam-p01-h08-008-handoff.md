# H08 consolidated 008 remediation — Owner validation handoff

Status: **ACC-01-IAM-P01-H08_CONSOLIDATED_REMEDIATION_SOURCE_COMPLETE_PENDING_OWNER_VALIDATION**.
Gate A BLOCKED; Production DISABLED. No engineering acceptance is granted.

## Authored source

- Additive 008 successor: exact identifier/timezone grants, owning workspace
  projection, private Audit MVCC fence and block-write trigger.
- Guarded successor port, fresh/upgrade dispatch, 008 readiness checks.
- Source/catalog authorization-contract stage and installed Audit body-set review.
- Mixed-isolation regression source and authenticated validation-only fixtures.
- Canonical Owner wrapper integration for optional runtime, HTTP, restart, Browser
  and sealing stages, with stage exit-code reporting and no automatic cleanup.
- [Authorization matrix](../acc01-iam-p01-h08-008-authorization-matrix.json) and
  [fence design](../03-architecture/acc01-iam-p01-h08-integrity-fence.md).

These are authored changes, not executed validation results.

## Source closure and evidence boundary

The authoritative `docs/acc01-iam-p01-source-delta.json` identifies the consolidated
008 candidate: 123 task paths, inventory itself excluded from file rows, exact
archived 007 predecessor, fixed changed/preserved sets, and unexecuted-validation
flags. Python and PowerShell consumers require that same schema/revision/count.
The preserved V2 diagnostic manifest and all of its source pins are independently
enforced. V1 snapshots and deployed 007 candidate remain historical evidence.

The new matrix maps all 26 historical implicit edges to successor source contracts.
AuthorizationCatalog checks inherited function/namespace/owner contracts and ACL/
policy comparisons, explicitly replaces the two obsolete raw workspace-read
expectations with denials, checks supplemental helper/projection privileges, and
verifies installed 008 bodies against pinned source. Unknown/missing predicates
fail the selected contract checks; catalog success is not a product Policy Allow.

Fresh install and upgrade verify exact historical integrity/workspace bodies before
008. Upgrade compares existing Identity, Organization, Governance and Audit rows
before and after the successor transaction, before new enrollment. Comparison data
(including credential verifier columns) remain in memory and are never exported.
The only new persistent product state is the approved Audit fence.

The source-complete label means authored source/tooling/documentation closure,
not passing compilation, tests, SQL or acceptance. Do not manufacture or refresh
historical evidence to satisfy inventory checks.

## Validation and operational restrictions

No tests, validators, SQL, Docker, migrations, runtime operations, cleanup,
Git commits or pushes were executed for this remediation. File reads and source
fingerprint bookkeeping used to author the inventory are not validation results.
`python scripts/validate_foundation.py` was not run under the explicit no-validator
instruction. No passing result is asserted. All behavioral outcomes in the new
matrix remain unobserved.

The failed historical H08 target, earlier targets and diagnostic snapshots are not
remediation targets. Preserve 006/007 migrations, deployed candidate manifests and
diagnostic V1/V2 pins. Fresh and upgrade runs require distinct new Owner-owned
isolated targets, independently reviewed Audit bodies and explicit capacity
admission. SQL catalog checks cannot replace actual PostgreSQL behavior.

## One canonical Owner workflow

Use `scripts/iam-p01-h08-owner.ps1`, not a new parallel validation runner.
Its intended modes are fresh 008, `-Upgrade` (007-to-008), and
`-Upgrade -UpgradeFrom acc01_006` (006-to-007-to-008).
`-RuntimeStages` requests DurableHTTP, restart, Browser and sealing after SQL
regressions. Source-only mode must never request deployment.

Run from the repository root in an Owner PowerShell session, with the approved
image already present locally and the existing reviewed interpreters/dependencies:

```powershell
& .\scripts\iam-p01-h08-owner.ps1 -OwnerRun `
  -PrivateParent ("C:\OwnerProtected\IAM-P01-H08-008-" + [Guid]::NewGuid().ToString('N')) `
  -Image 'postgres@sha256:86e0b703649d7a792bd9243ee28afc9d8f7c6b2b5638077c9d6882d4d472bbfd' `
  -RuntimeStages
```

This is the canonical command, not an instruction to bypass a failed stage.
It runs the eight existing source gates plus AuthorizationContracts, then Preflight
and Prepare, read-only AuthorizationCatalog/SQLRegression, independent AuditReview,
explicit Owner body-set hash/platform-body hash/database-bound prompts, protected
PostgreSQL regressions, Start, DurableHTTP, Restart readiness, RestartValidation
(the single actual restart), Browser and Seal. Browser executable approval is
prompted if `-BrowserExecutable` is omitted; no browser is installed automatically.
Read `audit-review.json`, including exact installed bodies, independently before
typing approval hashes. Check host-volume free space externally before approving
the database-size bound. A displayed hash alone is not an independent review.

For **real 007→008 upgrade**, use the same command with `-Upgrade`, a newly
generated private parent and all other arguments unchanged. For the historical
**006→007→008 chain**, additionally specify `-UpgradeFrom acc01_006`.
Each run creates a new baseline, verifies and commits the successor chain, then
enrolls through the restricted operator root. Run these as separate explicit
Owner decisions, not a loop or retry against a failed target.

`-SourceGatesOnly` is an alternative non-deployment selection and cannot be combined
with deployment/runtime options. It does execute the selected tests/builds.

## What the Owner must retain and evaluate

- Every stage stops on failure, preserving resources and printed evidence paths.
  Do not rerun Prepare, upgrade or PostgreSQL effects on that target.
- The final external cycle `report.json` records selected stages/exit codes,
  source report hashes/paths and whether runtime/upgrade were requested.
- `authorization-contracts.json`, `permission-validation.json`, `audit-review.json`,
  preparation/upgrade diagnostics and `restart-validation.json` are run-bound.
- A pre-seal stage journal records the selected successful stages. Seal requires
  successful current-candidate PostgreSQL/HTTP/Browser reports and artifacts,
  current-run SQL/catalog/restart evidence, allowed filenames and matching hashes.
  The final cycle report separately records Seal's actual exit code.
- Credential files, cookie values, tokens, SQL parameter values and raw exceptions
  are excluded from exported diagnostics/evidence. Backend PID/time correlation,
  allowlisted denied objects and function/line context are retained when available.
- Protected regressions cover restricted enrollment, default/explicit/unchanged
  timezone CHECKs, lifecycle/session behavior, workspace append and foreign scope
  denials, both fence interleavings, stale-snapshot `40001`, fresh block denial,
  historical READ COMMITTED blocking, rollback and direct private-access denials.

Actual fresh/upgrade/runtime behavior, concurrency outcomes, all source gates,
foundation/contracts checks and engineering acceptance remain Owner-validation
items. Exact historical log/frame/preparation attribution remains unresolved and
is not required to recognize the four source defects. Wrapper stage success is not
Owner acceptance, Production authorization or permission to clean up retained
resources. No automatic cleanup, staging, commit or push is performed.

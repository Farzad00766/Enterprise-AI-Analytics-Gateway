# ACC-01-IAM-P01-H06 — corrective source handoff

Status: **ACC-01-IAM-P01-H06_SOURCE_COMPLETE_PENDING_OWNER_VALIDATION**.
No tests, builds, validators, Docker/SQL/runtime/recovery operations, dependency
installations or Git writes were executed by the assistant. Gate A BLOCKED;
Production DISABLED. This status is source delivery, not runtime acceptance.

## Evidence and attribution

Preserve the H05 failed run
`nexus-val-65c925595cbb4ed9a0cc12e384aa9edf` under the Owner private parent.
Owner reports ownership/source/log-association/live-target checks passed, one
syntax error at character 32071, and committed state consistent with installer
transaction rollback. Exact historical statement equality remains unresolved.

**Confirmed source defect:** H05 006 line 514 column 24 is the incomplete CASE
boundary in the unparenthesized IF expression. PostgreSQL REL_17_7's
`expr_until_then`/`read_sql_construct` grammar stops at a depth-zero THEN, not
at the THEN belonging to the enclosing IF. Both CASE expressions are now
parenthesized. This is the probable historical Prepare cause, not a claim of
definitive log attribution. The unaccepted 006 successor is corrected and both
migration manifests rebound; historical 003/004/005 and FP005 sources are unchanged.

The earlier [investigation](acc01-iam-p01-h06-investigation.md) and its inventory
are historical checkpoints, not the current successor candidate. H05's exact
manifest bytes are archived at `../acc01-iam-p01-h05-source-delta.json`; its
SHA-256 remains `c17b704071f2a41d4abcfe97df914617c830a0f8cfb0cb7f3d32fd04efc49d2e`.
Neither archived manifest is an instruction to validate old hashes against
the corrected working tree. Owner evidence directories remain untouched.

## Corrective implementation and complete chain review

### SQL and least-privilege compatibility

- Parenthesized both CASE expressions in the receipt IF. No splitting on SQL
  semicolons, body rewriting by the installer, percent workaround or historical
  SQL edit is introduced.
- Distinct `requested_display_name` and `credential_value` locals; qualified
  identity table references remove variable/column ambiguity.
- Nullable scalar membership outputs avoid accessing an unassigned record for
  platform-only Identity detail reads.
- Workspace effective eligibility walks from the selected workspace UP through
  same-Organization parents, with an eight-node bound, visited-path cycle guard,
  active ancestor requirement and proof that a root was reached. It no longer
  requires the selected workspace to be a root or walks unrelated descendants.
- Reuse existing owning NOLOGIN roles and their existing FORCE-RLS policies:

| Boundary | Owner / restriction |
|---|---|
| Workspace eligibility / eligible scope reads | eaag_s051_organization_read; authorized root or authenticated/permission-checked projection |
| Organization active fact / subject Organization continuity projection | same owning read capability; EXECUTE only to eaag_s02_owner, PUBLIC revoked; continuity additionally checks current session/action permission |
| Platform/scoped IAM Audit writers / scoped head / activity | eaag_s06_audit_writer; existing Audit grants/policies, fixed search_path, closed caller identities, isolation and scope checks |
| Membership root and Identity reads | existing owner; select the authenticated Organization only AFTER permission checks; function SET clause restores transaction-local scope on return/error |

No new role, role membership, BYPASSRLS, disabled FORCE RLS, broad owner policy,
runtime table grant or runtime direct Audit append/head projection is added.
Existing generic scoped membership policies require transaction-local selection;
the Organization resource tables instead use their established owning read port.
Scoped Audit heads and platform heads go through owning functions rather than
table-owner reads that FORCE RLS would reject.

The correction implements existing local participant direction
([ADR-060](../adr/ADR-060-local-security-transaction-participants.md)) rather than
introducing a new architecture or product capability. Traceability:
IAM-P01-OWNER-AUTH-001, IAM-AD-011/012, IAM-UJ-001/002/003/010/011/015,
VAL-AD-001, mandatory Policy/Audit and tenant denial boundaries.

### Audit executor and login

`iam_p01_preparation.audit_reader` authenticates as eaag_s03_identity with its
own credential file, READ COMMITTED and READ ONLY, and verifies the isolated
endpoint/role/attestation envelope. Existing history TextClause objects go
directly to execute, not through `text(TextClause)`. AuditReview and restart
use this shared reader. PostgreSQL capacity validation routes only the closed
history SQL to a verified Identity connection; privileged metadata remains on
the positively verified owner connection. No SET ROLE or session impersonation.

Correction to the investigation's digest concern: canonical v1alpha1
`compute_digest(event)` hashes the event, not the previous chain link. Enrollment
reads the previous link inside its SERIALIZABLE root. Computing the event digest
before that root is NOT independently a nonempty-chain defect. No digest or
chain format is changed.

### Fresh installation and Prepare ordering

1. Validate candidate/image/fresh planned state; fresh diagnostic artifact;
   create and bind only task-owned resources; persist resource checkpoint.
2. Observe database/user/version/cluster/marker and persist ATTESTED. Close this
   read connection before opening the independent schema transaction.
3. Original Alembic base wrappers to s072_001, verified historical FP005 inventory
   through fp005_008, ACC-01 001/002 then 003/004/005/006, target installation
   function and eleven postconditions: all in one explicit schema transaction.
   Every ACC-01 ledger transition now requires exactly one affected row.
4. Persist schema-committed and schemaInstalled immediately after commit,
   independently of future fixture/artifact success. Recheck revision, Docker
   topology and exact database installation attestation.
5. SERIALIZABLE fixture root: two distinct eligible human principals and the
   actor's Argon2 verifier. Column signatures match base Identity plus additive
   006 regional defaults. Persist fixtures-committed only after actual commit.
6. Separately authenticated operator SERIALIZABLE root: six arguments match
   enrollment signature; authority and mandatory canonical Audit commit
   atomically. Persist enrollment-committed only after commit.
7. Publish fixture metadata; reverify Docker and the actual authenticated
   Identity envelope/canonical Audit history before publishing attestation.
   Prepared final state is MIGRATION_VERIFIED, not BEHAVIORAL_PARITY_PASSED.
   Application start/restart/HTTP/browser acceptance remain separate.

Additional concrete serialization defect found in this review:
the Python command document included absent optional fields as JSON null.
SQL rejects an `expectedVersion` key on creation even when null. The shared
document builder now omits absent optional fields without omitting required
fields; no validation guard is weakened.

## Persistent sanitized diagnostics and transaction uncertainty

`preparation-diagnostics.json` is a fresh candidate/run-bound atomic evidence
file. Every installer callback persists its bounded operation/migration and
repository source location. Failure records exception class and sanitized
SQLSTATE; no SQL, parameters, connection strings, passwords, credential
verifiers, cookies or source-code lines. Dependency/venv cursor frames cannot
replace the repository-owned attribution.

Schema/fixtures/enrollment transactions distinguish active, committed,
rolled-back, rollback-indeterminate and commit-indeterminate outcomes.
Commit failure is never labeled rollback success. A rollback failure or
diagnostic-write failure must not replace the primary SQL failure.
Independent durable phase checkpoints disambiguate later verification and
artifact publication failures. A process killed during a phase leaves its
last persisted state as incomplete/uncertain, not an inferred rollback.
Seal includes this diagnostic artifact but still excludes credentials.

## Partial recovery and cleanup

No in-place Prepare retry/adoption is implemented. A partial non-PLANNED run or
an existing diagnostic file is refused. Reconcile from its preserved evidence
and live catalog; use a different newly created private parent for H06.

- Rolled-back installer: exact Docker ownership and live database/user/version/
  cluster proof, no marker AND no application/installation schemas.
- Installed but later phase failed: exact marker and exactly one installation
  row matching task/cluster. Fixture/attestation files and schemaInstalled are
  not cleanup proof and are not required.
- Foreign/dirty/unmarked/mismatched target: fail closed; never remove resources.
- Crash before resource IDs were saved: explicit `RecoverCleanupBinding`
  observes and binds the COMPLETE original labeled resource set with original
  candidate/image/topology. It creates nothing, cannot change candidate/run,
  is PLANNED-only, and marks the run cleanup-only. Cleanup still independently
  authenticates SQL before any disposal. Missing/ambiguous resource sets stay
  blocked; do not provision resources to make recovery pass.
- Original cleanup journal/resource-ID ordering and evidence preservation remain.

The existing H05 failure is ATTESTED, so cleanup-only rebinding is neither
necessary nor appropriate for it. No cleanup is part of the default procedure.

## Authored regression coverage (NOT EXECUTED)

Application stage includes `test_iam_p01_h06.py` and diagnostic regressions:
actual receipt guard, distinct variables/null records, bounded ancestor direction,
private capability grants/GUC scope restoration, no RLS bypass/permissive policy,
Identity credential/target verification and TextClause routing, ledger rowcount,
safe repository source attribution, primary failure/rollback failure, commit
uncertainty, every catalog partial-phase classification, foreign/dirty cleanup
denial, no partial Prepare retry, and cleanup-only binding without provisioning.
Creation JSON absence semantics are covered independently.

`SQLRegression` is a distinct Owner-only READ-ONLY PostgreSQL regression on a
NEW attested current-H06 target. It extracts the actual corrected IF from 006,
compiles the legacy unparenthesized version expecting SQLSTATE 42601, compiles
the corrected version expecting success, checks live NOLOGIN/non-bypass owner
envelopes/FORCE RLS, and checks private foreign-target helpers are denied to
each authenticated runtime role. No schema installation, function creation or
business write is performed by this parser test. It refuses the preserved H05
run. Its intentional errors belong to the NEW H06 test run, not old evidence.

Existing PostgreSQL application scenarios still supply actual authorized and
cross-tenant behavioral coverage. Offline checks are not equivalent to those
runtime checks; parser/capability regressions alone are not runtime acceptance.
The application scenarios now also create same-ID root/child workspaces in two
isolated fixture Organizations, verify a non-root active child is eligible and a
foreign suspended ancestor is not, and exercise a real platform detail read with
null membership fields. The bounded scenario budget is conservatively 64 Audit
events rather than the previous four; explicit Owner hash/storage approvals and
the existing queue-capacity check remain mandatory.

## Consolidated guarded Owner procedure

Use the existing reviewed environment/dependencies. Do not rerun H05 Prepare,
modify its ownership/candidate labels or overwrite old evidence. No frontend or
contract content changed; Console/Contracts reruns are not needed for this delta.

```powershell
Set-Location 'E:\Enterprise AI Gateway'
$ErrorActionPreference = 'Stop'
if (Get-Variable PSNativeCommandUseErrorActionPreference -ErrorAction SilentlyContinue) {
    $PSNativeCommandUseErrorActionPreference = $false
}

foreach ($stage in @('SourceIntegrity','Preservation','Application','Boundaries')) {
    & pwsh -NoProfile -File .\scripts\acc01-iam-p01-owner-validation.ps1 -OwnerRun -Stage $stage
    if ($LASTEXITCODE -ne 0) { throw "H06 source validation failed: $stage" }
}

# Owner supplies a NEW, positively private, empty existing parent, not the H05 parent.
$parent = '<new-owner-verified-private-empty-parent>'
$image = '<reviewed-postgres@sha256:64-lowercase-hex>'
& pwsh -NoProfile -File .\scripts\iam-p01-isolated-owner.ps1 -OwnerRun `
    -Stage Preflight -Directory $parent -Image $image
if ($LASTEXITCODE -ne 0) { throw 'Preflight rejected; do not Prepare.' }

& pwsh -NoProfile -File .\scripts\iam-p01-isolated-owner.ps1 -OwnerRun `
    -Stage Prepare -Directory $parent -Image $image
if ($LASTEXITCODE -ne 0) { throw 'Prepare failed; preserve target/diagnostics; do not retry.' }

# Copy the exact newly printed run directory, NEVER the preserved H05 run.
$run = '<new-printed-H06-run-directory>'
foreach ($stage in @('SQLRegression','AuditReview')) {
    & pwsh -NoProfile -File .\scripts\iam-p01-isolated-owner.ps1 -OwnerRun `
        -Stage $stage -Directory $run
    if ($LASTEXITCODE -ne 0) { throw "H06 isolated validation failed: $stage; preserve target." }
}

# Only after reviewing audit-review.json, explicit hash, storage and queue capacity:
$approvedHash = '<owner-reviewed-installed-body-sha256>'
$approvedBytes = 0 # replace with an explicitly reviewed positive conservative bound
if ($approvedHash -notmatch '^[a-f0-9]{64}$' -or $approvedBytes -lt 1) {
    throw 'Explicit Owner Audit approvals required; no protected workload admitted.'
}
& pwsh -NoProfile -File .\scripts\iam-p01-isolated-owner.ps1 -OwnerRun `
    -Stage PostgreSQL -Directory $run -ApprovedAuditBodySha256 $approvedHash `
    -ApprovedMaxDatabaseBytes $approvedBytes
if ($LASTEXITCODE -ne 0) { throw 'PostgreSQL validation failed; preserve target.' }
```

For remaining integrated acceptance use the existing Start, DurableHTTP,
RestartValidation, Browser and Seal stages with the same explicit per-command
exit-code guards and new run directory. Browser still needs its reviewed
executable; no screenshot/visual operation is performed by the assistant.
No automatic Cleanup, infrastructure restart, dependency installation or Git
write is authorized by this command block. If the engine is unavailable, stop
protected execution rather than reconfiguring shared infrastructure.

Only when the Owner separately decides evidence is preserved and disposal is
appropriate may Cleanup be run on an exact chosen run directory. For the H05
run use its original ownership record/labels; do not substitute the H06 manifest.
Retained acc01_005 remains forbidden throughout.

## Limitations

Actual commands above have NOT run here. SQL syntax, permissions, transaction
behavior, successful cleanup, durable parity and runtime readiness are pending
Owner execution. No historical attribution, acceptance or production enablement
is asserted. The default failed H05 environment remains preserved.

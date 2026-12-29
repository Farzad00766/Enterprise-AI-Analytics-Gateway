# ACC-01-IAM-P01-H07 — enrollment authority / Audit permission correction

Status: **ACC-01-IAM-P01-H07_SOURCE_COMPLETE_PENDING_OWNER_VALIDATION**.
Gate A BLOCKED; Production DISABLED. No tests, builds, validators, Docker,
database operations, migrations, runtime operations, cleanup, dependencies or
Git writes were executed by the assistant.

## Owner evidence and protected preservation

Owner reports H06 SourceIntegrity, Preservation, Application, Boundaries and
eight static Preflight checks PASS. Schema installation COMMITTED, schema
verification PASS, fixtures COMMITTED, enrollment ROLLED BACK with 42501 at
`enrollment-authority-and-audit`. H06 candidate:
`fd3040cc4884524212366938b535367d32820af327013f68380eec9787b549d6`.

Preserve BOTH existing deployments:

- H05: `nexus-val-65c925595cbb4ed9a0cc12e384aa9edf`.
- H06: `nexus-val-a17a9c8cc13d471aae1b9fcd069e79d1`.

The exact H06 manifest is archived at
`docs/acc01-iam-p01-h06-source-delta.json`; H05 archive remains unchanged.
No ownership record, credential, existing committed database, historical
manifest, frozen SQL 003/004/005 or FP005 migration was modified.
H07 changes the unaccepted 006 **fresh successor candidate**, not the installed
H06 database. Do not retry Prepare or apply a patch to either existing target.

## Root cause and complete transitive permission path

**Confirmed source defect:** missing schema `audit` / privilege `USAGE` for
effective caller `eaag_s02_owner`. Function EXECUTE and namespace USAGE are
independent. No role inheritance or table ownership conveys this schema right.

| Step | session_user | effective current_user | Required boundary |
|---|---|---|---|
| Authenticated SERIALIZABLE enrollment call | eaag_fp005_operator | eaag_fp005_operator | governance USAGE and enrollment EXECUTE, already explicitly granted |
| Enter enrollment SECURITY DEFINER | unchanged | eaag_s02_owner | fixed search_path; operator/isolation/distinct eligible human checks |
| Read/lock principals | unchanged | eaag_s02_owner | owns Identity schema/tables; explicit human/status checks |
| Authority duplicate checks / provisional INSERT | unchanged | eaag_s02_owner | owns authority table; no tenant table or runtime grant |
| Resolve `audit.fp005_platform_chain_lock()` | unchanged | eaag_s02_owner | **audit USAGE missing in H06**; private function EXECUTE already granted |
| Enter chain lock / IAM append | unchanged | eaag_s06_audit_writer | existing NOLOGIN SECURITY DEFINER owner; Audit schema USAGE |
| Canonical event + outbox | unchanged | same writer | existing SELECT/INSERT and sequence USAGE; existing scoped/platform RLS policies |
| Advance platform chain | unchanged | same writer | owns chain function; SELECT/UPDATE through existing FORCE-RLS writer policy |
| Return / commit | unchanged | restored caller | one root commits authority, event, outbox and head together |

Why schema ownership matters: frozen s06_001 runs through the fresh installer
under its bootstrap connection and creates Audit without AUTHORIZATION
eaag_s02_owner. It revokes PUBLIC schema access and grants USAGE to the Audit
capabilities. Subsequent migrations give the runtime/FP005 roles their explicit
USAGE, but not eaag_s02_owner. That role is NOINHERIT/NOLOGIN and not the Audit
schema owner. Its ownership of the Governance enrollment function does not
confer Audit namespace access. Thus the first Audit-name resolution after
the provisional authority INSERT is denied, before the Audit writer can become
the effective role. Transaction rollback removes the provisional authority.

The source path identifies the exact missing object/right and is consistent with
Owner's phase/SQLSTATE evidence. The Owner supplied no server error message naming
the object; do not describe an unexecuted live catalog/log inspection as runtime
proof. A single optional read-only corroboration command is included below; it
does not block this independently justified source correction.

## Minimal correction / early admission guard

Only the existing NOLOGIN root receives:

```sql
GRANT USAGE ON SCHEMA audit TO eaag_s02_owner;
```

No CREATE, ALL, table privilege, role membership, LOGIN, BYPASSRLS, altered
schema ownership, runtime direct append privilege or permissive policy.
The existing EXECUTE allowlists and current_user/session_user/isolation checks
remain intact. This is namespace visibility for already authorized private
participant calls, not new business authority or a new product action.

A final 006 catalog-only envelope guard now fails the schema transaction before
fixtures if namespace/function/table/sequence prerequisites are absent.
SELECT and INSERT are checked separately: PostgreSQL privilege-list predicates
such as `SELECT,INSERT` establish ANY listed privilege, not all of them.
No protected function is invoked by that admission check.

## Subsequent boundary review and additional correction

- **AuditReview:** body metadata/counts stay on the positively attested owner
  connection; canonical history uses its separately authenticated Identity
  READ COMMITTED/READ ONLY connection. No SET ROLE or relaxed history check.
- **SQLRegression:** H06 incorrectly required `relforcerowsecurity=true` for
  historical `audit.events`. Frozen s06_001 enables RLS there and on outbox;
  its writer is deliberately NOT their owner. Corrected the test to check
  Organization FORCE-RLS separately from Audit enabled-RLS/nonowner writer.
  No historical table/policy was altered merely to satisfy the test.
  Both failed run IDs are explicitly denied as regression targets.
- **PostgreSQL:** workload admission still requires explicit Owner body hash,
  queue/storage approval and canonical history. No approval is automatic.
  New transitive enrollment and cross-tenant regressions run only inside the
  existing positively verified isolated application scenario chain.
  Corrected its pre-existing operator fixture `_audit_digest` helper to construct
  the required EventType enum rather than passing a string into AuditEvent;
  otherwise the protected suite would fail before testing operator enrollment.
- **Runtime startup / restart:** Identity verifier still enforces role flags,
  exact attestation/006, private execution envelope, canonical Audit function
  ownership and absence of direct tenant/Audit table rights. The added schema
  USAGE is on the NOLOGIN root, not a runtime credential. No Memory fallback.
- Existing transitive outbox FK, sequence, platform writer policies and
  chain-state SELECT/UPDATE were reviewed; no additional missing writer grants
  were identified in source. This is not a successful runtime test claim.

Architecture unchanged: owning NOLOGIN participants, single physical root,
mandatory Policy/Audit and accepted [ADR-060](../adr/ADR-060-local-security-transaction-participants.md).
Scope: IAM-P01-OWNER-AUTH-001, VAL-AD-001, IAM-AD-011/012; no P02/P03 work.

## Regression sources (authored, NOT EXECUTED)

`tests/identity/test_iam_p01_h07.py`:

- Minimal namespace grant and ordering before fresh-install admission guard.
- No ALL/CREATE/table grant or disabled FORCE-RLS.
- Effective enrollment root, authority-before-Audit order, no participant COMMIT.
- Independent writer SELECT/INSERT checks, not ANY-list privilege checks.
- Read-only inspector rejects a foreign run before Docker/SQL.
- Rollback comparison detects authority, event, outbox, head or tenant mutation.
- SQLRegression distinguishes the actual historical Audit RLS contract.

The existing protected PostgreSQL application suite now verifies:

1. Authorized enrollment has an active authority, correct canonical event and
   pending outbox obligation.
2. Identity and management logins cannot call enrollment; self/nonhuman enrollment
   and wrong isolation are rejected.
3. A valid distinct human gets a provisional authority INSERT, then a deliberately
   conflicting pre-existing Audit event forces SQLSTATE 23505 in the Audit
   participant. After root rollback, authority count remains zero and event,
   outbox, canonical head, memberships and assignments equal the pre-call
   snapshot. No trigger/RLS/privilege tampering is used to induce the failure.
4. Authenticated Identity verifies canonical history after these attempts.
5. An authorized platform Identity actor without foreign Organization membership
   cannot add a subject there: no authority/membership/assignment mutation, and
   exactly one mandatory denied canonical event/outbox obligation.

The failed Audit regression is not a runtime claim: it must run on a NEW H07
target under the Owner. It never writes to the preserved H06 database.

## Single consolidated guarded Owner procedure

Use the existing environment. Preserve old evidence and targets; no dependency
install, Docker reconfiguration, migration retry or Cleanup is part of this block.

```powershell
Set-Location 'E:\Enterprise AI Gateway'
$ErrorActionPreference = 'Stop'
if (Get-Variable PSNativeCommandUseErrorActionPreference -ErrorAction SilentlyContinue) {
    $PSNativeCommandUseErrorActionPreference = $false
}

# Optional ONE read-only corroboration on the original H06 run. No retry,
# protected function call, role switch, migration or database write.
$inspectPreservedH06 = $false
if ($inspectPreservedH06) {
    $oldRun = '<exact-existing-H06-run-directory-ending-a17a9c8cc13d471aae1b9fcd069e79d1>'
    & pwsh -NoProfile -File .\scripts\iam-p01-isolated-owner.ps1 -OwnerRun `
        -Stage InspectEnrollment -Directory $oldRun
    if ($LASTEXITCODE -ne 0) { throw 'Read-only H06 inspection failed; preserve target.' }
}

foreach ($stage in @('SourceIntegrity','Preservation','Application','Boundaries')) {
    & pwsh -NoProfile -File .\scripts\acc01-iam-p01-owner-validation.ps1 -OwnerRun -Stage $stage
    if ($LASTEXITCODE -ne 0) { throw "H07 source validation failed: $stage" }
}

# NEW Owner-verified private empty parent, not either preserved failed parent.
$parent = '<new-owner-verified-private-empty-parent>'
$image = '<reviewed-postgres@sha256:64-lowercase-hex>'
& pwsh -NoProfile -File .\scripts\iam-p01-isolated-owner.ps1 -OwnerRun `
    -Stage Preflight -Directory $parent -Image $image
if ($LASTEXITCODE -ne 0) { throw 'Preflight rejected; no Prepare.' }
& pwsh -NoProfile -File .\scripts\iam-p01-isolated-owner.ps1 -OwnerRun `
    -Stage Prepare -Directory $parent -Image $image
if ($LASTEXITCODE -ne 0) { throw 'Prepare failed; preserve diagnostics; no in-place retry.' }

$run = '<exact-new-printed-H07-run-directory>'
foreach ($stage in @('SQLRegression','AuditReview')) {
    & pwsh -NoProfile -File .\scripts\iam-p01-isolated-owner.ps1 -OwnerRun `
        -Stage $stage -Directory $run
    if ($LASTEXITCODE -ne 0) { throw "H07 isolated stage failed: $stage; preserve target." }
}

$approvedHash = '<owner-reviewed-installed-Audit-body-sha256>'
$approvedBytes = 0 # replace only with an explicitly reviewed positive conservative bound
if ($approvedHash -notmatch '^[a-f0-9]{64}$' -or $approvedBytes -lt 1) {
    throw 'Explicit Owner Audit approvals required; no protected workload admitted.'
}
& pwsh -NoProfile -File .\scripts\iam-p01-isolated-owner.ps1 -OwnerRun `
    -Stage PostgreSQL -Directory $run -ApprovedAuditBodySha256 $approvedHash `
    -ApprovedMaxDatabaseBytes $approvedBytes
if ($LASTEXITCODE -ne 0) { throw 'H07 protected regressions failed; preserve target.' }
```

Console/Contracts/MemoryHTTP content is unchanged; do not rebuild merely for this
SQL/validation delta. Remaining integrated acceptance uses the existing Start,
DurableHTTP, RestartValidation, Browser and Seal stages with the same explicit
per-command exit guards and NEW H07 directory. All previous failed environments
remain preserved by default. No new screenshots or visual operations were made.

Inspector output includes fixed role/object metadata, ACL booleans, RLS flags,
zero-row rollback counters and a count of the known `schema audit` error phrase.
It never returns raw logs, SQL bodies, parameter values, credential verifiers,
passwords, connection strings or configuration values. It requires the exact H06
run ID/candidate, original Docker ownership/topology and fresh live SQL identity,
marker/cluster/installation/revision proof before metadata reads.

## Delivery limit

Source corrected and successor manifests rebound; no H07 executable result or
runtime acceptance exists yet. The earlier H06 PASS results remain Owner evidence
for their exact archived candidate, not claimed validation of H07.

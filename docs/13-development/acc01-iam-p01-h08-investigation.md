# H08 — complete enrollment boundary investigation

Status: INVESTIGATION COMPLETE; Owner catalog attribution confirmed.
Corrective successor and validation: [H08 handoff](acc01-iam-p01-h08-handoff.md).
The diagnostic chronology below is historical; it does not request another
diagnostic cycle after the Owner's explicit correction authorization.
H07 runtime candidate and all three failed deployments remain unchanged.
No tests, validators, Docker/SQL, runtime, cleanup or Git writes executed here.
Gate A BLOCKED; Production DISABLED.

## Follow-up after Owner's first H08 diagnostic

Owner reports all four stages passed, H07 audit schema USAGE true, inspected
ACL/role envelopes matched, one activity EXECUTE mismatch, and all platform
policy classifications UNKNOWN. No denied-object log attribution was established.
These results supersede any inference that the original namespace defect persists.

The original recognizer was defective: global whitespace/cast deletion followed
by parenthesis deletion does not reliably normalize PostgreSQL deparsing and can
change literal semantics. In particular `(column)::text`, `character varying`
coercions and coercions of an entire ARRAY require operand-aware handling.
The actual catalog expression was deliberately not returned, so its exact
unrecognized representation is NOT known from the Owner evidence.

Replaced it with a bounded closed expression grammar. It parses conjunction,
equality, IS NULL, grouped operands, function arguments, ARRAY and supported
text/varchar casts, preserving grouping and literal case/whitespace. Complete
AST equality against the two pinned source forms is required; trailing tokens,
OR/NOT, extra functions/casts/predicates and unknown shapes stay UNKNOWN.
No database policy expression is executed. New evidence includes expression
SHA-256, length, grammar-parsed flag and literal/identifier-redacted structure.
Tests include PostgreSQL-style parenthesized column/array coercions, literal
preservation and unsupported syntax; authored, NOT EXECUTED.

### Activity edge: genuine required privilege, not an inspector-only expectation

Actual SQL call site: `identity.iam_p01_read`, activity branch, returns
`audit.iam_p01_activity(p_digest,p_org,p_target)`. That Identity function is
SECURITY DEFINER owned by eaag_s02_owner, invoked through the management runtime.
Audit activity is SECURITY DEFINER owned by eaag_s06_audit_writer; explicit
EXECUTE is currently granted only to Identity/management runtime roles. NOINHERIT
root ownership does not inherit those grants. Therefore Owner's catalog
EXECUTE=false is a proven reachable defect. The projection independently checks
current session/platform or scoped activity permission and target membership,
then uses the owning writer's Audit SELECT policies. PUBLIC/runtime table grants
are neither needed nor appropriate.

The activity edge is NOT on enrollment's call graph. It must not prevent
independent catalog-based attribution of the enrollment INSERT policy. The
inspector now reports it separately while allowing enrollment attribution when
all enrollment-relevant prerequisites are proven. No EXECUTE grant has been
added merely to satisfy the inspector; the coherent remediation is held at the
requested live-evidence boundary.

### Runtime scope and intentionally denied edges

P01 does not expose general platform/scoped role assignment or revocation:
those are P02 and are not authorized by this task. P01 platform-authority
enrollment is an operator-only root; membership lifecycle does not imply role
administration. Runtime calls to private append/head/Organization projections
remain intentionally denied; only owning roots may invoke them. Existing
direct public activity EXECUTE does not convey table SELECT and still requires
current authentication/permission. No new role memberships are justified.

Pending consolidated correction must cover the confirmed activity edge AND
the proven platform INSERT contract, including principal-change, role-assignment
and authorization-denied as actually emitted by the closed IAM writer, without
granting arbitrary event types/actions/scopes. Policy roles/ACLs alone do not
bind a row to a specific private function, so a permissive event-type-only
policy is not accepted automatically. Review the established Audit participant
and historical writer guarantees before choosing successor mechanics.
Frozen FP004/FP005/003–005 bytes remain immutable; existing H07 database stays
read-only. No successor migration/version/readiness change is made speculatively.

One next action remains the diagnostic command below, rerun with the structural
recognizer against the SAME preserved H07 target. This is not a new Prepare.
If it still returns UNKNOWN, sanitized structural evidence identifies the
unsupported representation; no broad policy or grant should be substituted.

## Independent source finding

H07's missing schema USAGE correction is distinct from this finding.
Frozen `fp004_001_platform_identity_audit.sql` lines 12–25 grant the Audit
writer platform SELECT and outbox INSERT, but its platform **event INSERT**
policy accepts only authentication/resource-read. The original FP005
execution-owner event policy applies to eaag_fp005_execution_owner, not to
eaag_s06_audit_writer. Roles are NOINHERIT with no memberships.

006 enrollment becomes eaag_s02_owner, inserts a provisional authority, then
calls private Audit SECURITY DEFINER functions as eaag_s06_audit_writer.
Its event is role-assignment. The generic Organization INSERT policy cannot
admit platform rows: NULL organization_id cannot equal a selected Organization.
Thus source indicates INSERT WITH CHECK rejection on audit.events, not a missing
table GRANT. This remains a source-proven incompatibility; actual H07 attribution
requires the catalog/role/log corroboration below. Repeated SQLSTATE/source-line
alone is NOT proof. No corrective policy change has been made.

## Complete enrollment permission matrix

| Operation / nested participant | Effective role | Namespace / ACL | RLS / transaction |
|---|---|---|---|
| Enter enrollment | eaag_fp005_operator | governance USAGE, enrollment EXECUTE | SERIALIZABLE; distinct active human principals |
| Principal SELECT FOR SHARE/UPDATE | eaag_s02_owner | identity USAGE; table SELECT/UPDATE through ownership | Identity principal table; no tenant-policy bypass |
| Authority SELECT/INSERT | eaag_s02_owner | governance USAGE; owns authority table | no implicit tenant/membership grants |
| Resolve Audit chain/append | eaag_s02_owner | audit USAGE (H07 correction); explicit private EXECUTE | no role inheritance |
| Chain SELECT FOR UPDATE | eaag_s06_audit_writer | audit USAGE; chain SELECT/UPDATE | existing singleton FORCE-RLS writer policy |
| Duplicate event SELECT | same writer | audit.events SELECT | existing scoped/platform SELECT policies |
| Allocate sequence | same writer | audit_sequence USAGE | nontransactional sequence gaps are not event commits |
| Canonical platform INSERT | same writer | audit.events INSERT | **existing platform INSERT policy excludes role-assignment** |
| Outbox INSERT and FK | same writer | audit.outbox INSERT/SELECT; event SELECT | pending/zero-attempt/platform-event EXISTS policy; FK enforced |
| Chain advance | same writer | private function EXECUTE; chain UPDATE/SELECT | singleton FORCE-RLS; previous digest/head monotonicity |
| Root commit/rollback | original operator connection | no participant COMMIT | authority/event/outbox/head atomic; failure rolls back root |

Audit events/outbox use enabled RLS with a nonowner writer. Organization tables
and chain state retain their historical FORCE-RLS contracts. No trigger/policy/
role change is authorized by diagnosis.

## Remaining runtime paths covered by the same inventory

- Platform IAM create/update/lifecycle/denial: principal-change and
  authorization-denied also fall outside the identity-only platform writer
  INSERT policy; resource-read is admitted. Fixing enrollment alone would leave
  these same writer/policy mismatches.
- Organization/workspace IAM Audit: writer uses existing scoped event and
  outbox policies, selected org, integrity_status -> integrity_lock (delivery
  SECURITY DEFINER), and scope-specific advisory lock. No platform-policy
  assumption should be applied to this path.
- Identity history/readiness: separate authenticated Identity login, bound/page
  EXECUTE, writer SELECT policies and fixed search_path. No protected append.
- Organization eligibility/subject projection: established NOLOGIN read owner
  plus existing policies, private root EXECUTE, permission checks.
- Lifecycle/coverage: Identity/Governance capability owners, existing continuity
  calls and scoped policies, SERIALIZABLE mutation root.
- Inspector enumerates these owning function edges, role envelopes, schema
  visibility, enrollment table privileges, sequence and actual event policies.
  Unknown/restrictive policy expressions produce UNKNOWN, never guessed Allow
  or a definitive denied-object claim. It does not evaluate arbitrary policy SQL.

## One Owner read-only diagnostic

Run from the repository root, using the existing interpreter:

```powershell
& .\.venv-fp005\Scripts\python.exe -B .\scripts\iam_p01_h08_permission_inspect.py `
  --owner-run `
  --directory 'C:\OwnerProtected\IAM-P01-H07-Isolated-86116684c46c400fac2f1833deb101e9\nexus-val-dd4f7d666d774e22b32e49ea444e3a64'
if ($LASTEXITCODE -ne 0) { throw 'H08 attribution incomplete; inspect sanitized stage results; preserve target.' }
```

Return only JSON. The inspector first pins the H07 manifest/migration and exact
run, verifies original Docker topology/IDs/labels and live cluster/database/
marker/installation/006. Then it reads catalog ACLs/owners/RLS/policy expressions
in a READ ONLY transaction, rolls back and disposes. No SET ROLE, enrollment,
DML, migration, protected function execution or policy-expression execution.
Existing logs are read with bounded tail; raw contents are excluded. Aggregate
log matches are explicitly not a same-backend statement/context association.

`h07AuditNamespaceCorrectionObserved` answers whether schema USAGE succeeded.
`permissionMismatches` identifies actual schema/function/table edge failures.
`platformEventDecisions` symbolically classifies only recognized pinned policy
forms; exact applicability, nonowner/non-bypass flags and privileges must agree
before `CATALOG_PROVEN_ROW_POLICY_MISMATCH` is emitted.

Source additions only:
`scripts/iam_p01_h08_permission_inspect.py`,
`tests/identity/test_iam_p01_h08_inspect.py`, this investigation.
Tests authored, not run. H07 manifest is deliberately not rebound until definitive
diagnosis and the coherent corrective successor are ready.

# Phase 1 Slice05.2 / 05.2.1 — final isolated validation closeout

## 1. Executive outcome

**CONDITIONAL ACCEPTANCE — DOCUMENTED NON-BLOCKING LIMITATION.** Actual user-operated
PostgreSQL validation succeeded: focused integration2/2, PostgreSQL regression133/133 and
combined509/509, zero failures/errors/skips. All378 published and472 prior identifiers are
retained in the509 unique population. The Central Policy Engine isolated subset is ready for
architecture-owner isolated acceptance and pre-commit review, subject to two explicitly
documented non-blocking limitations (section16): the revocation test's `expectedRejectionReached`
diagnostic marker stays false because the test uses direct assertions rather than the marker
helper, and the committed REVOKED membership state is inferred from the enforcement denial
rather than independently read back. Neither is a security gap. No production authorization.

## 2. Verified published baseline

main HEAD and local origin/main are9cfd72c969986763f3e7af2c8dc15513d13c3757 (message
feat(platform): add tenant context resolution and scoped continuity validation). Slice05.2
and05.2.1 remain uncommitted; nothing is staged. No fetch/pull/remote server-state claim.
Published validated population378 (247 offline +131 PostgreSQL) is retained. Pre-closeout
comparable inventory1061 files at C:\Users\user\AppData\Local\Temp\opencode\slice052-closeout-before.json.

## 3. Combined Slice 05.2 and 05.2.1 scope

Slice05.2 established the typed policy domain, fixture PAP, resolver-backed PIP, deterministic
reference PDP, canonical decision mapping, mandatory obligation capability checks and a
single-use synthetic PEP. Slice05.2.1 reconciled the approved D01–D08 direction and added typed
complete selection, exact grant/positive-constraint separation, same-target restrictive max-rows
composition, immutable action declarations and a hardened origin-bound PEP. This closeout reviews
both as one isolated Central Policy Engine foundation, not production authorization.

## 4. D01–D08 reconciliation

[Decision record](slice-05-2-1-policy-semantics.md) and
[machine reconciliation](../slice-05-2-1-contract-reconciliation.json) classify each direction
against FR-POLICY-001..003, FR-PDP-001, SEC-POLICY-001, SEC-TENANT-001, existing schemas and
ADR-020/021/036/039. D01/D02/D04/D06 are compatible internal refinements; D03 is explicitly
supported by the max-rows obligation and minimum-limit composition; D05/D08 were already
implemented; D07 (production integration) remains deferred. No public schema, OpenAPI, effect
enum or ADR status changed; ADR-060 unchanged. Architectural-direction approval is not
production acceptance.

## 5. Implemented authorization semantics

Immutable validated definitions/revisions; explicit complete selection manifests; exact-scope
grants; positive mandatory constraints (satisfied/violated/indeterminate); deterministic
multi-revision combining (deny precedence, missing/unknown blocks, no grant not-applicable,
one valid scoped permit required); same-target max-rows minimum with provenance; bounded typed
expressions; default-deny; normalized five-outcome decisions; mandatory capability and audit
gates. Unsupported platform/resource levels, analytics mappings and other obligation families
fail closed.

## 6. Policy selection and completeness

PolicySelection binds a manifest reference, exact target and required revision identities;
completeness is derived from required/loaded equality, never a caller boolean. PlannedPolicies
owns the closed fixture selection; omitted expected revisions are indeterminate, unavailable
source is evaluation-failure, caller omission/substitution is denial. Genuine empty complete set
is distinct from incomplete. No durable production ancestor discovery or epoch consistency.

## 7. Grant and Constraint separation

GrantPolicy wraps the immutable PolicyRevision to an exact target. ConstraintRevision is an
internal positive requirement type that can never create a permit. All required expressions
true means satisfied, false means violated, unknown means indeterminate; empty requirements
reject. A constraint containing permit-shaped rules is rejected as reclassification. Only
same-organization explicit organization-to-workspace restrictions are supported; no inheritance.

## 8. Combining semantics

[Truth table](slice-05-2-1-policy-semantics.md#combining-truth-table): explicit deny/violated
constraint denies; mandatory unknown blocks; satisfied constraints alone cannot authorize;
multiple grants combine compatible restrictions deterministically, never first-match. Legacy
single-revision profile still rejects multiple matching rules inside one revision (documented,
not silently expanded). Deterministic canonical ordering; input order never changes effect,
restrictions, provenance or denial reasons.

## 9. Obligation composition

Only max-rows (integer1..10000, unit rows, same resource revision/action/scope and enforcement
phase) is represented, validated, composed, capability-checked and actually enforced by the
integer-tuple synthetic result-manager harness. Minimum selection; conflicting duplicate
identity, incompatible target/phase/scope reject; commutative/associative/idempotent and
restrictively monotone (offline-tested). Provenance preserves every distinct contributing
revision. Column sets, row predicates, masks, timeouts, bytes and exposure/locality/destination
obligations remain unsupported; no SQL translation or real query filtering.

## 10. Authoritative fact ownership

Identity owns sessions/principals, Organization Management owns scope/membership, Governance
owns candidates; the accepted Slice05.1 resolver remains the sole PIP entry. Resource facts are
explicitly synthetic. No parallel store, cache, cross-context repository query, new production
provider, arbitrary client attribute dictionary or context-TTL extension. Fabricated context or
resource origin cannot authenticate.

## 11. Action registry boundaries

ActionDeclaration/ActionRegistry expose immutable metadata derived only from existing Governance
mappings; known canonical analytics actions may be declared without a mapping and remain
non-executable. Isolated evaluability, production facts, production enforcement and enabled are
distinct; production activation is rejected. No client registration endpoint; declaration grants
nothing; evaluator/target still require the existing `action_permission` mapping.

## 12. PEP hardening

IssuedDecision is an opaque origin-bound local handle. Enforce consumes before checks, binds
original authentication and invocation object identity, actor/subject/context versions,
scope/action/resource, selection manifest and effective obligations/expiry. It revalidates
context, re-reads selection/resource, re-evaluates against current facts and rejects any changed
semantic result. Trusted capability and mandatory audit checks precede the synthetic operation.
Single-use and concurrent local consumption are tested (bounded two-worker: exactly one operation).

## 13. Existing security boundary preservation

No existing Governance mutation Authority port, exact-scope role behavior, independent workspace
membership, administrator continuity, principal disablement coordination, mandatory audit intent,
database transaction boundary or readiness gate was replaced or bypassed. Production composition
rejects before inspecting dependencies; the isolated engine is never wired as production
authority. ADR-060 is unchanged.

## 14. Actual user-operated preflight results

Three artifacts (`slice-05-2-1-user-preflight01-preflight.json`,
`slice-05-2-1-user-integration01-preflight.json`,
`slice-05-2-1-user-regression01-preflight.json`) each record passed=true,
revision=s051_001, disposableMarkerAndRolesVerified=true. Preflight verifies marker/roles/revision
read-only; it does not inspect live production state beyond the disposable marker.

## 15. Actual focused PostgreSQL integration results

[Integration](../slice-05-2-1-user-integration01-integration-results.json): testsRun=2,
testsPassed=2, failures/errors/skips empty, exit0. Both identifiers
`test_policy_postgresql.PolicyPostgresTests.test_real_resolver_allows_only_composed_synthetic_result`
and `...test_real_membership_revocation_blocks_issued_policy_handle` are present and executed
(not merely discovered). Both also appear in the PostgreSQL and combined regressions.

## 16. Diagnostic-marker investigation

Both new tests report `expectedRejectionReached=false`. This is a diagnostic-only limitation,
not a missing boundary. The tests use `capture_test_failures()` (safe DB-event capture from
`eaag_persistence.diagnostics`) and direct assertions; they do not invoke the
`expected_rejection()` marker from `slice051_diagnostics`, which is what would set the flag.
The revocation rejection is a product `AuthorizationDenied("Scoped context unavailable")`
raised by `membership_projection` (`packages/persistence/src/eaag_persistence/context_organization.py:23`)
when the revoked organization membership yields no row; it carries no SQLSTATE, so
`databaseEvents==[]` is correct. The exact boundary is asserted via the message match plus
`assertEqual(events, [])` plus zero invocations. Historical JSON is preserved and the marker is
not retrospectively rewritten.

## 17. Membership revocation assertion review

Per-item classification is machine-recorded in
[integration assertion review](../slice-05-2-closeout-integration-assertion-review.json).
Directly asserted: initial context/selection/Allow, precise rejection message, prevention of the
synthetic operation and absence of unrelated DB exceptions. Established by reviewed helper: real
session authentication, initial authoritative membership, committed revocation (Coordinator
`finish()` physical commit) and revoke-after-issue ordering. Inferred but not independently read
back: the persisted REVOKED membership status (only the enforcement denial demonstrates it). No
item is missing or would undermine the claimed boundary.

## 18. Positive integration assertion review

The positive test directly asserts real resolver-backed Allow, the composed max-rows value1, the
returned synthetic result `(1,)` and one operation invocation. Applicability/grant/constraint/
composition/provenance are established by the typed selection path (itself covered by35 offline
tests) and the reviewed evaluator. The max-rows bound is actually applied by `SyntheticOperation.perform`
before result release. Only the synthetic adapter is invoked; no real query result filtering,
row-security enforcement or production mutation is performed or claimed.

## 19. Actual PostgreSQL regression results

[PostgreSQL regression](../slice-05-2-1-user-regression01-postgresql-results.json): testsRun=133,
testsPassed=133, failures/errors/skips empty, exit0. This is131 historical PostgreSQL tests
plus2 new policy integration tests, all unique. Focused integration is a subset and is not added
again to133.

## 20. Actual combined regression results

[Combined regression](../slice-05-2-1-user-regression01-all-results.json): testsRun=509,
testsPassed=509, unique509, failures/errors/skips empty, exit0. This is376 offline +133
PostgreSQL. Overlapping focused suites are not added.

## 21. Historical test identifier parity

[Closeout review](../slice-05-2-closeout-evidence-review.json) records: published378 retained
(missing0), prior472 retained (missing0), offline376 and PostgreSQL133 within the509 unique
population, no duplicates or hidden skips. Earlier283/342/355 retention remains established by
the preserved Slice05.1 superset.

## 22. Offline and quality evidence

Reviewed final Slice05.2.1 artifacts: offline376/376, policy122/122, combining18/18,
obligations7/7, PEP26/26, architecture33/33, contract/parity167/167; all failure/error/skip
arrays empty. Final quality (Ruff check/format, Mypy106 source files + runner script, import
boundaries78 modules/no violations, pip check) all exit0 in
`slice-05-2-1-final02-quality-results.json`. Retained unsuccessful attempts
(policy-attempt01, offline-attempt01, quality-attempt01) document their remediation and are not
rewritten. Overlapping suites are not summed into the unique count.

## 23. Foundation validation

[User Foundation](../slice-05-2-1-user-regression01-foundation-results.json): passed=true,
errors=[], warnings=[]. Actual counts:2781 relative links,409 Markdown files,60 ADRs,
295 requirement/acceptance definitions,203 required pages,25 schemas,108 mapped/89 positive
examples,585 rejected negative mutations,59 contracts,1676 parsed JSON,2 YAML,41 OpenAPI
operations,353 OpenAPI examples,19 issues,11 assertions,18 backlog tasks. The notValidated scope
is preserved; structural validation is not production authorization, licensing, compatibility,
performance or deployment evidence.

## 24. Migration and dependency integrity

No migration, grant, role, RLS or trigger change; no new migration. Applied migrations,
including s051_001, remain unchanged. Last-confirmed revision is s051_001 per the user preflight
artifacts, not an independently inspected live database. No dependency installation or lock
change. Only package discovery and quality/import-boundary/runner paths extended in the existing
development distribution.

## 25. File integrity

Fresh pre-closeout1061-file inventory and the preserved Slice05.2/05.2.1 inventories confirm
historical successful/failed evidence, benchmarks, applied migrations, dependency locks, earlier
ADRs, resources/images and unrelated user work are unchanged. Final
`docs/slice-05-2-closeout-integrity.json` records intended edits/additions, protected unchanged
hashes and no staging. Private ignored connection configuration is excluded without a comparable
baseline and no credential value is reproduced. Prior user removal of untracked
compose.override.yaml remains separate and absent.

## 26. Backlog and VAL disposition

P1-010 remains **Partial**; P1-009 and prerequisites remain Partial. The isolated subset and its
actual user validation are recorded; production-dependent work (production policy source/epochs,
resource/source facts, analytics mappings, runtime/audit integration, external-engine
conformance) remains outstanding. VAL-001/002/006/013/016/017 and all other issues stay Open;
VAL-006 gains isolated semantic, obligation and real-resolver integration evidence only.

## 27. Remaining limitations

No platform/resource policy levels, inherited grants, analytics action mappings, general
obligation families, real row/column/mask/SQL/export/AI/BI enforcement, durable policy storage or
selection/epoch consistency, distributed replay protection, production transaction-bound
authorization or effect atomicity, TOCTOU elimination, retraction of delivered results, durable
audit/recovery or external-engine conformance. The synthetic PEP and audit adapters are trusted
in-process fixtures, not a malicious-code sandbox. The509-test population is not exhaustive
policy security certification.

## 28. Remaining acceptance blockers, if any

None for the isolated subset. Two documented non-blocking limitations (section16): the false
diagnostic marker and the inferred persisted-membership state. If independent persisted-state
assertion or marker instrumentation is later desired, it is a separately scoped, non-blocking
enhancement — not a corrective security fix.

## 29. Exact next authorized action

Architecture owner reviews this report, the closeout evidence and assertion-review artifacts,
the semantic/security matrices and the full unstaged diff/inventory, then grants isolated
acceptance and authorizes the pre-commit security review. No further implementation, database
operation, dependency change or protected-runtime enablement is performed by this closeout.
The user alone performs staging/commit/push after a separate publication review.

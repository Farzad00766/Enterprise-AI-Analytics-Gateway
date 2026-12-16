# FP-004 — formal Owner engineering acceptance

Product: **ORACLE NEXUS** — Enterprise AI Analytics Gateway.
Authority: the Product Owner explicitly and finally approved formal bounded
engineering acceptance in the “Formal Owner Acceptance — Acceptance Registration
and Final Publication Freeze” instruction. This records that actual approval,
not an agent recommendation or inferred acceptance.

**EAAG-FP-004_DUAL_PROFILE_IDENTITY_SESSION_ENGINEERING_ACCEPTED**

Publication: **PENDING_OWNER_PUBLICATION**. Visual acceptance: separate; not
supplied or inferred. FP005 NOT_STARTED. M1 and First Release are not accepted
as complete. Gate A BLOCKED; Production DISABLED.

## Accepted baseline and implementation

Branch `main`; published HEAD `099b56a421fb09cc192366299a02b187d0eac159`;
tree `4219a140278078bc6d36c95256f84f5056296598`.
FP001/002/003 remain accepted and published. FP004 is accepted, not yet published.
FP004-D01 is OWNER_APPROVED and implemented: explicit Controlled Memory and
Controlled PostgreSQL using shared application/security/HTTP/frontend contracts,
owning persistence ports, no parallel authentication and no automatic fallback.

B01 canonical platform Audit; B02 same-physical-transaction Identity/Audit;
B03 exact dedicated-target verification/restricted capabilities; B04
storage-independent current account; B05 cross-profile security parity:
**all RESOLVED in the accepted controlled scope**.
Forward-only migrations `fp004_001` and `fp004_002` were executed only against the
verified newly created target. Historical migration artifacts remain unchanged.

## Accepted actual evidence

- [Engineering closure and complete A01–A45 matrix](fp-004-engineering-closure.md):
  **45 PASS, 0 FAIL, 0 BLOCKED, 0 NOT APPLICABLE**.
- [SQL architecture, capability/security/migration disposition](fp-004-postgresql-executed.md).
- [Actual PostgreSQL/test IDs and stage history](../fp004-postgresql-validation-results.json):
  **81 FP004 + 13 runtime unit + 6 runtime real socket HTTP = 100 nonduplicated**.
- Historical frontend evidence: **138 tests / 11 files reused**, not newly run.
- Architecture: **109 modules, zero violations**. Ruff and Foundation PASS.
- [Actual HTTP and durability](../fp004-durability-results.json):
  both profiles, CSRF/exact Origin/cookies/logout/expiry; app and PostgreSQL restart
  using the same volume/cluster, account/credential/Audit/throttle/revocation
  preserved, valid prior session accepted and revoked prior session denied.
- [Closure results](../fp004-closure-results.json).

No successful engineering test or frontend build was repeated for acceptance
registration. Historical failed/recovered stages remain evidence, not erased.

## Accepted preservation reconciliation

Accepted statement: **“Git canonical content preservation and working-tree byte
preservation from the recorded initial execution snapshot.”**

884 protected paths: 663 raw-byte identical to baseline, 221 exclusively LF
baseline/CRLF working-tree differences; C/D/E counts zero in the recorded
snapshot-to-final scope. Normalized bytes and all 221 Git canonical identities
match. All 884 current hashes match `integrated-initial-inventory.json`; all
18 excluded artifacts preserved. Do not claim raw baseline-byte equality for
all paths or preservation before the recorded snapshot.
Historical database contents were not accessed.

## Retained limitations and future responsibility

[Issue/limitation register](open-issues-and-validation.md#fp004-accepted-controlled-limitations):
local HTTP cookie exception; bounded 4096-event platform Audit; no external
delivery/production secrets; plain SHA256 privileged-DBA threat model; libpq 16.4
and CVE-2025-1094 caveat; principal-self only; no operational SLO/capacity/recovery
validation; trademark clearance unverified; synthetic blocklist/bootstrap limits.
No global VAL issue closes.

Future persistent platform operations must review current/expected Audit
consumption, remaining capacity and fail-closed behavior before exhaustion,
including before FP048 if needed. No discarded mandatory events or implicit
capacity approval. No capacity/source implementation change is authorized here.

## Publication freeze

Functional bytes were captured before this documentation change and verified
unchanged afterwards, including runtime scripts, tests, locks, migrations,
frontend/brand/Velora/screenshots. Only authorized documentation/evidence/
instructions/inventory changed. No stage/commit/push.

Final proposal: `docs/fp004-publication-candidate.json`; exact detached digest:
`docs/fp004-publication-candidate.sha256`. No numeric inventory hash is embedded
in an inventoried source file, avoiding circular hashing.
Pre-acceptance inventory digest:
`3638142fe501d8a28090a62d390e96db0875bcf8cb779c08ee85de3dff276250`.
[Owner operation guide](fp-004-owner-startup.md).

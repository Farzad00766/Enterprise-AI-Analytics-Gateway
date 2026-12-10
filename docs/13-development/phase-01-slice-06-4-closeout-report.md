# Slice 06.4 — Accepted isolated audit foundation closeout

**Disposition: ACCEPTED — ISOLATED VALIDATION ONLY (AUD-ACCEPT-01, 2026-12-10).**

Scope: P1-011, FR-AUDITINTENT-001, ADR-020/048/060, VAL-017; organization-scoped durable intent, restricted PostgreSQL audit persistence, synthetic delivery, lease fencing and bounded integrity remediation. No production authorization. The current review was offline; all live database operations and Windows tests were user-operated. Prior evidence is immutable. No Git operation was performed by the reviewer; the closeout overlay is limited to documentation and evidence archival.

## Evidence reconciliation

The four uploaded archives contain 36 distinct evidence members (13 prior artifacts, 22 live artifacts and one preservation report). All 13 prior evidence SHA-256 bindings match the original Live Validation Patch manifest. The 12 successful live stages form 11 exact predecessor hash links and 10 matching companion hashes. All stage source maps match the independently checked 212-entry local source binding. The prior 190 evidence files and 19 applied migration artifacts match the Slice 06.3 closeout inventory; both new s064_001 migration artifacts match the reviewed manifest. The user separately reported a successful 1,260-file installed manifest check, zero mismatches; that check was not re-executed on Windows by the reviewer. See the [machine-readable evidence inventory](../slice-06-4-closeout-evidence.json) for actual digests, test IDs, snapshots and preservation report.

## User-operated validation

| Tag | Verified outcome |
|---|---|
| review01 | 604/604 offline; 803 exact discovery IDs; clean Foundation; no DB connection |
| mig01 | s063_001 -> s064_001 committed; 26 previous tables and sequence preserved; cleanup not required |
| ver01 | Independent snapshot matched migration |
| rep01 | Ledger no-op; identical snapshot |
| ver02 | Pre-regression independent snapshot matched |
| int01 | 19/19 PostgreSQL Integrity tests |
| audit01 | 66/66 PostgreSQL Audit tests, including Integrity |
| pg01 | 199/199 PostgreSQL tests |
| all01 | 803/803 combined; zero failures/errors/skips; clean Foundation and benchmark |
| capafter01 | Final snapshot matched combined |
| rep02 | Ledger no-op after regressions |
| ver03 | Independent final snapshot matched capture and repeat |

604 offline and 199 PostgreSQL identifiers are disjoint and their union equals the 803 discovery/combined IDs. All 690 historical discovery identifiers are retained. The test populations overlap across stages; counts must not be added. Foundation is structural only (1,946 JSON files, 432 Markdown documents, 3,032 relative links, 60 ADRs, 295 requirements/acceptance definitions, 25 schemas, 89 positive examples, 585 negative mutations, 41 OpenAPI operations, 353 examples). Both benchmark records report no exported passwords or verifiers. No production performance or licensing claim is made.

## Migration and security disposition

The actual committed revision is s064_001. All 26 prior table snapshots and sequence [6359, true] matched; the new table audit.integrity_blocks had zero rows as predicted. The catalog moved from 34 to 38 functions, 8 to 12 Audit capabilities and 26 to 27 tables. Exactly two prior function definitions changed: audit.recover(text) and audit.transition(text, text, text, text, text, integer). Four new functions were added: audit.integrity_lock, audit.integrity_history, audit.integrity_block and audit.dispatch_ready. All subsequent captured security and privilege projections match the committed state. No direct Runtime table/column access, owner membership or PUBLIC EXECUTE is recorded. The integrity block owner has INSERT and SELECT only on the block table. Exact policy/capability checks succeeded in the staged harness. The final security digest is `7e23ab6d7029bd1baba9e6d33c5d83863cc697d8bd687268e8432b75eee17639`. Do not modify the 21 applied migration artifacts. Repeat proves ledger-based no-op, not independent replay of migration SQL.

## Historical preservation and fixture attribution

The user-operated external inspector used a read-only repeatable-read transaction and a separate subsequent read. Both matched ver03, including the final sequence [9681, true]. The uploaded report binds the exact inspector bytes and mig01/ver03 evidence. Thirty subset count/digest comparisons (six tables at five stage endpoints) match the respective original stage snapshots. Four audit/mutation sets have zero unlinked rows. Organization/workspace partitions use reviewed fixture grammar/run-counter candidates with exact prior digest as the acceptance oracle. Six preserved baseline populations total 15,444 rows, not distinct business entities.

| Table | Baseline | Final |
|---|---:|---:|
| audit.events | 6335 | 9645 |
| audit.outbox | 6335 | 9645 |
| audit.claim_ids | 179 | 340 |
| s06_test.mutations | 12 | 18 |
| organization.organizations | 1843 | 2151 |
| organization.workspaces | 740 | 866 |

Nineteen other prior tables have identical endpoint count and digest. The sole remaining prior table, s04_test.audit_intents, has five rows at both endpoints but different content, consistent with explicit synthetic TRUNCATE/repopulation in tests/integration/access/test_access_postgresql.py:setUp. It is not claimed preserved. The 45 new integrity blocks are linked to fresh synthetic fixture scopes and authoritative events within each stage sequence window: 0/11/11/11/12 newly added in mig01/int01/audit01/pg01/all01. Every stage block snapshot and projection matches. There is no claim of method-level attribution, prevention of transient changes, privileged authenticity or external anchoring. The final test database intentionally retains fault fixtures; do not clean or repair it as part of closeout.

## Accepted disposition and remaining obligations

AUD-ACCEPT-01 records explicit architecture-owner approval on 2026-12-10. AUD-INTEGRITY-002 is closed **only for the tested isolated remediation**. AUD-LEASE-001 and AUD-VALIDATION-003 retain their earlier isolated remediation dispositions. INT-R01 rejected quarantine mutation and INT-R02 exact policy inspection have live validation in the tested scenarios; INT-R04 staged migration/test workflow has executed successfully. INT-R03 has explicit limited isolated approval, not resolution: arbitrary SQL with trusted dispatch credentials may bypass complete adapter validation or assert an unjustified latch; GUC scoping is not arbitrary-SQL authorization. Full chain validation remains in the trusted adapter; bounded history (4096 events per organization), conservative time/page limits and fail-closed handling remain. No automatic repair/unblock; synthetic transport, at-least-once delivery design, no production worker, distributed send fence, retention, external anchoring, recovery/restore or full platform-scope audit certification. Lease and concurrency tests demonstrate covered interleavings only. No crash-proof migrator cleanup guarantee. No production runtime authorization.

P1-011 remains Partial; VAL-017 Open; Gate A Blocked; Production Runtime Disabled. P1-012 remains Not started. The Secret Management slice may proceed only as isolated synthetic development after controlled publication; it must not waive VAL-013/017 or INT-R03. Before publication, verify the installed closeout overlay, run structural verification on the real checkout, review Git diff and secrets exclusions, then obtain explicit publication authorization. No automatic commit or push. The present decision approves isolated acceptance and preparation for publication, not staging, committing or pushing.

## Acceptance record and evidence locations

Architecture-owner approval was explicit in the project conversation on 2026-12-10 (not a cryptographic signature). The accepted scope is Slice 06 through 06.4, not the full P1-011 production objective. See the [acceptance record and full inventory](../slice-06-4-closeout-evidence.json), [combined test report](../slice-06-4-user-live-all01-tests.json), [final verification](../slice-06-4-user-live-ver03.json), and [read-only preservation report](../slice-06-4-historical-preservation.json). The [archived inspector](evidence/eaag064_preservation_review.py) is the original externally run byte sequence, retained for reproducibility only. Do not execute it from the repository. No test or database operation is required by this documentation-only overlay. Historical reports and all 21 applied migration artifacts remain byte-identical.

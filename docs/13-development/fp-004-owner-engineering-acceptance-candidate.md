# FP-004 Owner engineering acceptance candidate

**SUPERSEDED BY FORMAL OWNER ACCEPTANCE**:
[actual approved acceptance record](fp-004-owner-engineering-acceptance.md).
The recommendation below is retained as historical pre-approval evidence;
its pending status is no longer the current engineering disposition.

**PENDING_OWNER_APPROVAL**

Package status: **EAAG-FP-004_IMPLEMENTED_PENDING_OWNER_ACCEPTANCE**.
Recommended bounded classification:
`EAAG-FP-004_DUAL_PROFILE_IDENTITY_SESSION_ENGINEERING_ACCEPTED`.
This is a recommendation, not an Owner acceptance or publication authorization.
Visual acceptance is separate and has not been supplied.

Baseline main `099b56a421fb09cc192366299a02b187d0eac159`,
tree `4219a140278078bc6d36c95256f84f5056296598`.
FP004-D01 direction and dedicated protected execution were explicitly approved.

## Engineering disposition

[Final A01–A45 matrix](fp-004-engineering-closure.md):
**45 PASS, 0 FAIL, 0 BLOCKED, 0 NOT APPLICABLE**, bounded controlled scope.
[B01–B05 resolution and actual SQL architecture](fp-004-postgresql-executed.md).
[Actual test IDs/stage history](../fp004-postgresql-validation-results.json):
81 FP004 plus 19 runtime tests = 100 nonduplicated; previous 138 frontend tests
are reused, not counted as new execution.
[Actual HTTP, app and database restarts](../fp004-durability-results.json):
same container/volume/cluster, existing live session accepted, revoked session
denied, existing credentials/Audit/throttle/bootstrap state retained.

Initial and final historical source/excluded-byte verification is distinct from
Docker metadata checks; historical databases were never accessed. No old
migration modified, frontend redesign, browser workflow, Git stage/commit/push,
production activation or Gate closure.

Known controlled limitations and dependency caveats are retained in the final
matrix and SQL report, including local HTTP cookie exception, platform Audit
capacity/no delivery, SHA256 privileged-DB threat model and libpq 16.4 caveat.
[Owner startup guide](fp-004-owner-startup.md).

## Publication identity without circular hashing

Authoritative proposal: `docs/fp004-publication-candidate.json`.
Its exact detached SHA256: `docs/fp004-publication-candidate.sha256`.
The numeric hash is intentionally not copied into a file included in the
inventory: that would create a circular source binding. The detached file binds
the exact proposal; the final response supplies its value.

Earlier blocked matrix/checkpoints are retained in Git task history and
historical FP004 evidence; they do not represent the current disposition.
Gate A remains BLOCKED; Production DISABLED. FP005 has not begun.

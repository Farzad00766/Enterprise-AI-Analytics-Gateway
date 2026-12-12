# Slice 07.2.6 offline implementation report

The [Architecture Owner decision](slice-07-2-6-architecture-decision.md)
resolves the [retained-target fixture blocker](slice-07-2-6-policy-fixture-blocker.md)
by assigning the two real Policy tests to a separate disposable PostgreSQL
17.7 cluster. The canonical target remains the single continuation endpoint.

| Finding | Implementation |
|---|---|
| VAL-R09-01 | The isolated Policy fixture creates fresh principals and scopes, commits membership state using the existing service and resolves it through the real restricted Context adapter. It retains committed synthetic rows on the isolated cluster. |
| VAL-R09-02 | The legacy fixture helpers check the owner runner's consent, exact run ID, method scope and canonical migrator identity before destructive setup or registering reset cleanup. Stage 09 keeps the 16 canonical legacy populations empty. |
| VAL-R09-03 | The Audit case preserves the legacy pending `InvalidValue` and expects `DependencyUnavailable` from the version-aware committed read. Both contracts have offline regression coverage. |
| VAL-R09-04 | The bounded collector reuses static phases, sanitized exception categories and known SQLSTATEs. It records individual results and ordered cleanup diagnostics without exporting exception text. |

The Stage 09 workflow binds 129 offline, 66 canonical PostgreSQL and two
isolated Policy cases to one single-use checkpoint. Both target captures are
independently recorded. The recovery result and read-only owner acceptance
retain the original failed evidence, original candidate11 and candidate02
source maps, and fresh corrective source and validation bindings. Stage 10
and Combined use the isolated target for the same two IDs and keep the
remaining 212 PostgreSQL identifiers on the canonical target. Combined also
runs every reviewed offline identifier. The legacy-empty and rebuild
preconditions remain in force on the canonical target.

The [owner handoff](slice-07-2-6-owner-handoff.md) provides separate commands
and authorization points. Catalog equivalence, physical target identity and
live fixture behavior remain subject to separately authorized owner validation.
No live operation, private configuration access, or Git staging occurred.
Stage 10 remains unauthorized, Gate A remains Blocked and Production Runtime
remains Disabled.

## Final continuation validation

The final offline candidate uses `candidate04`. The exact original Stage 09
population remains 197 (129 offline, 66 canonical PostgreSQL and two isolated
Policy PostgreSQL cases); no extra Stage 09 cases are selected. Stages 10 and
11 partition the complete 214 PostgreSQL identifiers as 212 canonical plus two
isolated Policy cases. Combined additionally binds every current offline ID.
The controlled regression drives actual recovery dispatch and normal predecessor
validation through Stage 16, without connecting to either database.

Additional denial coverage checks server-marker/version mismatch, canonical
fixture target mismatch, cross-target checkpoint substitution, mismatched
consumption evidence, duplicate component IDs and lost canonical commitments.
All earlier test identifiers and evidence remain preserved. Live provisioning,
catalog equivalence and actual multi-target integration remain unexecuted.

The reproducible packaging command is:

`python -B scripts/package_slice0726_review.py --tag candidate04 --output <fresh-review-zip>`

The package includes the final reports and companions, all public review source
and documentation, migration files, both actual historical consumption markers,
the architecture decision and owner handoff. Its manifest verifies packaged
file hashes and current source fingerprints; it excludes itself from its
internal file-hash list to avoid recursive hashing.

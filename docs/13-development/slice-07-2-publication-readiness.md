# Slice 07.2 publication readiness

**Proposed publication only.** The checkout is on `main` at
`13b7250c0320189fdebb45dae426c60f97d92441`, tree
`8e8c66732c5a09d8ed8decaadd7446e9cd6f43b1`. The index is clean. The
accepted Candidate02 source digest is
`4aa85f97149129ecfb8f40b0456307e9e9e570e98baba7d670c3b82cb3e0c3b8`.

The [publication manifest](../slice-07-2-final-publication-manifest.json)
lists the exact proposed changes and accepted evidence bytes. It separates
accepted sources and tests, validation infrastructure, applied migrations,
governance and engineering documentation, historical failures, and acceptance
evidence. The two immutable historical archives referenced directly by the
recovery and attestation code are required evidence dependencies. Standalone
review archives, detached review metadata, temporary artifacts, caches,
environments and private configuration stay outside the Git allowlist. The
empty disposition-consumption directory is retained locally and recorded in
the manifest. Git cannot represent empty directories. Preserve the owner
checkout and its markers whenever evaluating replay protection.

The [acceptance decision](slice-07-2-final-engineering-acceptance.md) is the
current engineering status overlay for the source-bound governance records.
The [Phase 01 backlog](phase-01-backlog.md), [traceability matrix](../02-requirements/requirements-traceability.md),
[validation and open-issue register](open-issues-and-validation.md),
[technical coverage](technical-validation-coverage.md), and
[readiness gates](readiness-gates.md) retain their archived bytes. The existing
[ADR index](../adr/index.md) remains the architecture decision register.
Engineering implementation, previously executed validation, bounded Owner
acceptance, publication, and production approval remain distinct.

The open production risks and [historical isolated discrepancy](slice-07-2-historical-discrepancy-record.md)
remain recorded. Inherited repository lint and formatting debt remains as
recorded in the [Candidate02 quality evidence](../slice-07-2-7-quality-candidate02.json).
Independent review should verify the allowlist, published evidence scope,
source and package digests, and preservation of local markers. Any later Git
staging, commit or push requires explicit separate authorization. Gate A
remains Blocked, Production Runtime remains Disabled and Slice 08 remains
outside this work.

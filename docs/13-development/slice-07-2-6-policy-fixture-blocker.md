# Slice 07.2.6 Policy fixture compatibility blocker

**Implementation stopped at the required architecture gate.** With the existing
fixture authorizations, the retained target cannot both provide the required
committed Policy integration proof and remain eligible for the Stage 10
legacy-empty check.

## Why the retained target is blocked

1. Both Policy cases borrow the Context fixture, which borrows the Coordination
   fixture. The latter registers and calls a global reset before its mandatory
   run-ID lookup. Stage 09 removes inherited run IDs and allows fixture consent
   without the legacy-rebuild flag. Restoring a run ID would let setup proceed
   through the existing destructive path without addressing its authorization.
   [Policy setup](../../tests/integration/policy/test_policy_postgresql.py#L42) ·
   [Context setup](../../tests/integration/context/test_context_postgresql.py#L56) ·
   [Coordination setup and reset](../../tests/integration/coordination/test_coordinated_postgresql.py#L71) ·
   [Stage authorization](../../scripts/run_slice072_handoff.py#L72) ·
   [Stage environment and namespace allocation](../../scripts/run_slice072_handoff.py#L363)
2. Fresh synthetic identities avoid namespace collisions. They still require
   committed principal and credential rows, a real login session, and
   Organization membership and role facts in the existing schemas. The
   revocation path updates and commits the membership row. Revalidation opens
   an independent restricted read-only snapshot, so a savepoint or leaving
   fixture setup uncommitted would not exercise the required path. Revocation
   and logout update state and leave committed rows behind.
   [Identity persistence](../../packages/persistence/src/eaag_persistence/identity.py#L117) ·
   [Session persistence](../../packages/persistence/src/eaag_persistence/identity.py#L172) ·
   [Membership persistence](../../packages/persistence/src/eaag_persistence/membership.py#L71) ·
   [Committed revocation](../../packages/application/src/eaag_application/governance/service.py#L210) ·
   [Independent snapshot](../../packages/persistence/src/eaag_persistence/context_read.py#L30)
3. All 16 legacy-empty table populations are zero in the retained capture,
   including the identity, membership and governance tables the fixture
   requires. Stage 10 first requires exact predecessor equality and then rejects
   any nonzero guarded population before fixtures start. Leaving fresh committed
   rows would fail that gate. Removing them from the retained target would
   require a reviewed destructive fixture capability with explicit consent.
   The existing Stage 09 authorization has no such path. Legacy reset consent
   is limited to the authorized legacy stages and cannot be used to make the
   Stage 10 precondition pass.
   [Guarded tables](../../scripts/run_slice071_handoff.py#L37) ·
   [Predecessor equality and legacy guard](../../scripts/run_slice072_handoff.py#L492)

The verified Stage 08 SHA-256 is
`acc615b6b0d923aa3aa9247f6c6eda8ca836e5e52b4e0a9425beb886144df5c5`.
The verified failed Stage 09 SHA-256 is
`777e08cd1a29cc35d5ec3c95fc8873c8cfbe68e776efe9eb60aede89ea9bbe3e`.
Its full retained capture hashes to
`213a7a1801f74a786fb76361c8aa4d0e5b0bc549ea451e4dac95667256a4cef3`.
The Stage 08 history validator passed offline. All 70 source bindings and
1,011 existing identifiers remain intact, including the 197 original Stage 09
identifiers. The historical reports and both consumption markers are preserved.

## Proposed isolated-target design for Architecture Owner review

Run the two real Policy cases on a separately provisioned disposable target
with revision `s072_001`, the reviewed restricted role and catalog profile,
and independent verified target identity. Leave committed synthetic principals,
sessions, membership revocations and governance rows on that target for
evidence. The tests must still exercise the real independent resolver,
committed revocation, issued-handle revalidation and bounded synthetic effect.
Any future destructive helper would need explicit target-specific consent and
must validate authorization, target and run identity before setup or cleanup.

Bind a single Stage 09 recovery proof to the exact 197 original identifiers
with no overlap or omissions. Bind the 195 other cases to the canonical target
and the two Policy cases to their isolated target. For each target, record the
exact population, source fingerprints, before/after captures, catalog, and
bounded case outcomes. Apply full retained-state equality and preservation to
the canonical target. Bind both result reports to the same reviewed one-use
checkpoint and a separate owner acceptance. A missing or unsuccessful result
blocks acceptance. Stage 10 would use the accepted canonical continuation
endpoint and independently enforce its unchanged preconditions.

No target was provisioned or authorized. No source correction, validation
run, owner handoff, or candidate ZIP was produced because the assignment
requires stopping at this blocker. No PostgreSQL access, private configuration
access, fixture execution, cleanup, rollback, migration, privilege change, or
Git staging, commit, or push occurred. **Stage 10 remains unauthorized. Gate A
remains Blocked and Production Runtime remains Disabled.**

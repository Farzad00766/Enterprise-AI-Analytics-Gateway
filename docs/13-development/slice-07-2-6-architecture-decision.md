# EAAG — Slice 07.2.6 Architecture Decision and Implementation Continuation

## Architecture Owner Decision

The Policy fixture compatibility blocker report is accepted.

The isolated-target architecture is approved for bounded offline implementation.

Continue the existing Slice 07.2.6 assignment, incorporating the following architectural requirements. Do not restart the investigation or create another independent recovery framework.

This approval authorizes design and offline implementation only. It does not authorize target provisioning, migration execution, PostgreSQL access or live validation.

## A. Independent Integration Validation Target

Design a separately isolated PostgreSQL validation target using:

- A dedicated PostgreSQL container.
- PostgreSQL 17.7, matching the canonical validation environment.
- A dedicated volume and distinct connection configuration.
- Independent credentials and verifiable target identity.
- The exact reviewed migration chain through s072_001.
- Equivalent restricted role, grant, RLS, capability and catalog security profiles.
- Synthetic data only.

Do not clone canonical database contents.

Do not share the canonical target's volume or credentials.

The target must be independently identifiable and must fail closed if a provisioning or fixture operation resolves to the canonical target.

Document separate owner-operated commands for future provisioning, migration, catalog verification and fixture execution.

Do not execute those commands.

## B. Stage 09 Execution Population

Preserve the exact original 197 Stage 09 identifiers:

- 129 offline cases.
- 66 PostgreSQL cases on the canonical target.
- 2 real Policy PostgreSQL cases on the isolated target.

The isolated Policy cases are:

- test_real_membership_revocation_blocks_issued_policy_handle
- test_real_resolver_allows_only_composed_synthetic_result

Preserve their real resolver, committed membership mutation, independent transaction visibility, issued-handle revalidation and bounded synthetic-effect assertions.

Do not replace real integration behavior with mocks, skips or synthetic success reports.

The offline cases must remain database-independent.

Any newly selected cases must be explicitly identified and bound into the reviewed execution inventory.

## C. Fixture Safety

Complete the previously approved Audit exception correction and destructive fixture authorization work.

Require authorization, target identity, run identity and applicable scope checks before destructive setup or cleanup can be registered or executed.

Canonical Stage 09 execution must not invoke legacy resets or leave new rows in any of the 16 guarded legacy-empty table populations.

The isolated Policy target may retain its committed synthetic identity, session, membership and governance rows.

Do not automatically delete, reset or destroy the isolated target after execution.

Preserve the existing separately authorized legacy-rebuild workflow where applicable.

## D. Unified Recovery Evidence

Reuse the existing reviewed recovery and acceptance primitives.

Bind all target-specific execution reports to one reviewed Stage 09 recovery checkpoint.

The checkpoint must bind:

- Immutable historical evidence.
- Failed v725-audit evidence.
- Exact canonical retained capture.
- Reviewed corrective source fingerprints.
- Complete execution populations.
- Independently verified isolated target identity and catalog.
- Exact authorized attempt and component tags.

The checkpoint must be single-use.

If the execution is divided into multiple owner-operated commands, implement a bounded component lifecycle that prevents replay, duplicate execution, substitution or reuse across checkpoints.

Record before/after captures, exact test identifiers, outcomes and sanitized diagnostics for each database target.

Require the disjoint union of all component results to equal the reviewed Stage 09 population.

Reject missing, duplicate, unexpected, skipped, failed or errored cases.

Do not manufacture a passed original Stage 09 record.

Canonical preservation and isolated-target validation must be independently verified.

Never merge isolated row commitments into canonical row commitments.

The accepted canonical after-state is the continuation endpoint.

## E. Stage 10 and Stage 11 Compatibility

Before completing implementation, inspect the PostgreSQL and Combined execution paths.

Determine and implement the required offline orchestration changes so that:

- All 214 existing PostgreSQL identifiers remain covered.
- All existing offline identifiers remain covered.
- The corrected Policy fixture is compatible with later regression execution.
- Canonical legacy-empty preconditions remain unchanged.
- Existing authorized legacy-rebuild behavior remains supported.
- Historical and current source bindings remain independently verifiable.
- Multi-target results, if required in later stages, have exact population binding and separate target evidence.

Do not leave an unresolved known target compatibility problem for Stage 10 or Stage 11.

Preserve the original normal execution paths where applicable.

## F. Acceptance and Continuation

Implement the previously requested distinct Stage 09 owner acceptance record.

Require successful unified recovery proof, complete target evidence, exact canonical endpoint verification and explicit Architecture Owner authorization.

Ensure actual dispatch and predecessor validation paths support continuation through Stage 16.

Do not automatically authorize Stage 10.

## G. Validation and Delivery

Complete all applicable requirements from the previous Slice 07.2.6 prompt.

Add focused offline regressions for:

- Canonical and isolated target identity mismatch.
- Cross-target configuration substitution.
- Missing destructive-operation consent.
- Checkpoint and component replay.
- Missing or duplicate test identifiers.
- Missing or tampered target evidence.
- Canonical preservation and legacy-empty checks.
- Unified recovery acceptance.
- Recovery-aware continuation through Stage 16.

Preserve all 1011 existing test identifiers.

Run complete offline regression, PostgreSQL discovery only, architecture checks, candidate Ruff, formatting, mypy and Foundation validation.

Produce the complete independently reviewable ZIP, including actual validation evidence, manifests, inventory, architecture decision and owner handoff.

## Execution Boundaries

Offline implementation only.

No container creation or deletion.
No target provisioning.
No PostgreSQL connection.
No migration execution.
No private configuration access.
No fixture execution.
No cleanup, reset or rollback.
No product security logic changes.
No historical evidence modification.
No Attribution or Stage 08 rerun.
No Stage 09 live recovery.
No Git staging, commit or push.

Stage 10 remains NOT AUTHORIZED.
Gate A remains BLOCKED.
Production Runtime remains DISABLED.

Expected status:

SLICE_07_2_6_OFFLINE_IMPLEMENTED_PENDING_INDEPENDENT_REVIEW

Stop for independent review.
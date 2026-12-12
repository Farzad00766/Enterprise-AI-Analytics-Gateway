# Slice 07.2.3 owner-operated Attribution recovery

Independent source review and Architecture Owner approval precede any live
operation. The original Stage 07 remains failed. The expected retained fixture
is the exact failed after-capture at `s072_001`. Use an exclusive owner window
and preserve all existing evidence and assessment-consumption markers.

Each command below represents a separate decision and invocation. Use the
portable validation Python and individually selected fresh tags. In each
command, supply these common arguments using the independently reviewed
manifest's `approvedSourceSha256` and the three passed offline evidence tags.

```text
--reviewed-source-sha <approved-source-sha> --offline-tag candidate11
--quality-tag candidate11 --foundation-tag candidate11
```

Every stage after the offline review binds the exact successful offline-review
record with `--review-tag <review-tag>` and `--review-sha <review-file-sha>`.

1. **Offline review.** Independently verify the manifest, original evidence
   chain, validation reports and companions before reviewing live intent.
   The command accesses no database.

   `python -B scripts/run_slice0723_recovery.py --stage review --tag <review-tag> --authorize-review <common-arguments>`
2. **Read-only recovery assessment.** Separately authorize the observation.
   Bind the successful review record. Verify that its complete capture equals
   the retained failed after-state. A failed or unavailable observation stops
   the workflow.

   `python -B scripts/run_slice0723_recovery.py --stage assess --tag <assessment-tag> --review-tag <review-tag> --review-sha <review-file-sha> --authorize-read-only <common-arguments>`
3. **Independent checkpoint approval.** The Architecture Owner verifies the
   assessment and its file hash, chooses the one fresh attempt tag, and records
   the approval. This command accesses no database.

   `python -B scripts/run_slice0723_recovery.py --stage approve --tag <checkpoint-tag> --review-tag <review-tag> --review-sha <review-file-sha> --previous <assessment-tag> --previous-sha <assessment-file-sha> --attempt-tag <attempt-tag> --authorize-architecture-owner <common-arguments>`
4. **Stage 07 diagnostic revalidation.** After a separate fixture decision,
   provide the exact checkpoint hash and the preapproved attempt tag. The
   runner first consumes the assessment and rechecks the database state. If
   those checks succeed, it runs the seven reviewed Attribution cases in fresh
   synthetic scopes and captures the resulting state. The original race,
   candidate-absence, and unrelated-scope assertions must all succeed.

   `python -B scripts/run_slice0723_recovery.py --stage attempt --tag <attempt-tag> --review-tag <review-tag> --review-sha <review-file-sha> --previous <checkpoint-tag> --previous-sha <checkpoint-file-sha> --authorize-architecture-owner --authorize-read-only --authorize-fixtures <common-arguments>`
5. **Independent result review.** Verify the attempt and companion hashes,
   all seven identifiers and outcomes, zero skips, the complete after-capture,
   historical and failed-run preservation, and catalog equality. Diagnostic
   observations alone do not accept Attribution. Stop for owner disposition
   even after a successful run. Stage 08 remains outside this handoff.

Stop on changed hashes, roles, revision, catalog, commitments, missing exact
observer evidence, or any failed, incomplete, unconfirmed, or skipped result.
Leave evidence and markers in place. The procedures never grant permission to
retry, reset fixtures, remove integrity blocks, alter migrations or privileges,
or restore older contents over the failed attempt. See the
[diagnostics and recovery contract](slice-07-2-3-diagnostics-and-recovery-contract.md).

## Recovery continuation after the second failed attempt

The Slice 07.2.3 checkpoint `v723-checkpoint` and its attempt `v723-attempt01`
are consumed and frozen. Do not reuse the checkpoint, remove its consumption
marker, or recover against the earlier `v722-attr` endpoint. A separately
authorized continuation uses the exact failed after-state of `v723-attempt01`
as the retained endpoint and requires exact historical linkage to the retained
`v722-attr` after-state.

The continuation follows the same five decisions above with a fresh review,
read-only assessment, checkpoint and attempt tag. The assessment must verify
exact equality with the `v723-attempt01` after-state (revision `s072_001`,
12 full v1alpha2 commitments, all 27 prior row commitments preserved), and the
attempt must pass the complete seven-case population with the corrected exact
blocking observation, a committed dispatch latch, a completed durable-latch
boundary (entered then completed, with no failed outcome), contender `BLOCKED`,
candidate absence and unaffected unrelated scope. The failed-attempt additions
from both `v722-attr` and `v723-attempt01` remain protected and are never
rebuilt, reset or dropped. A new checkpoint is single-use and requires fresh
independent assessment and Architecture Owner approval.

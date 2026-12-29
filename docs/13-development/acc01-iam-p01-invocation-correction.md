# IAM-P01 Final Owner Invocation Correction

**Status:** `IAM-P01_ENGINEERING_COMPLETE_PENDING_FINAL_OWNER_ACCEPTANCE`

This addendum records a narrowly scoped, acceptance-critical source correction
discovered while executing the consolidated Owner procedure against the real
Windows environment.

## Predecessor engineering closure

The prior engineering closure report and all preserved live engineering
evidence remain byte-for-byte historical records bound to predecessor candidate:

`docs/acc01-iam-p01-source-delta.json`
SHA-256 `2d2604adea3d615700c22d2a50943ee2d5559e5c91720bf9178ebd8f4278b467`

Engineering closure report:

`docs/13-development/acc01-iam-p01-engineering-closure.md`
SHA-256 `0c43d8fc40ecd3dc9dda3a6f8cba14afd8cd63f09764349bd94adee9a53d345d`

Those records were not rewritten. They continue to describe the prior
engineering-only live cycles on synthetic task-owned targets. Those cycles are
not official Owner acceptance evidence.

## Confirmed defect and correction

The official targeted Browser runner
`scripts/iam-p01-h08-browser-targeted-owner.ps1` dot-sourced
`scripts/iam-p01-h08-targeted-owner.ps1` without preserving caller parameters.
The dot-sourced helper declares its own top-level `param` block with
`[switch]$OwnerRun` and string parameters `PrivateParent` and `Image`; dot-sourcing
it initialized those variables in the caller's scope and overwrote the official
runner's true `OwnerRun` switch with false. The runner then exited with
`OwnerRun required; no stage executed.` before creating evidence.

The fix preserves the caller's `OwnerRun`, `PrivateParent`, and `Image` values
across the dot-source boundary and restores them immediately afterward. No
security gate, approval boundary, migration, domain, application, persistence,
Audit, Policy, or contract source was changed.

## Final candidate identity

The final candidate manifest remains
`docs/acc01-iam-p01-source-delta.json` and contains the same 25 changed rows,
220 preserved rows, 245 task paths and 26 H08 changed-path declarations. Only
the changed-file row for
`scripts/iam-p01-h08-browser-targeted-owner.ps1` was updated.

Final candidate SHA-256:

`7a5b43b55f37967f25ccb4d26909b0720340bfbb263758d867bbcc850c07da5e`

Corrected official runner:

`scripts/iam-p01-h08-browser-targeted-owner.ps1`
SHA-256 `d1ba9bf0c0dcd02f5ce4e62f9fbc5ed5d6513eb289298c205ea8681cf99b4b4e`
(75892 bytes)

## Narrow validation boundary

Actual Windows invocation-boundary tests executed after this correction
reached the genuine independent Owner approval boundary for:

- official targeted Browser runner (`iam-p01-h08-browser-targeted-owner.ps1`);
- official full Owner runner Fresh mode (`iam-p01-h08-owner.ps1`);
- official full Owner runner Upgrade006 mode (`-UpgradeFrom acc01_006`);
- official full Owner runner Upgrade007 mode (`-UpgradeFrom acc01_007`).

Each test ran the actual script entrypoint with fresh targets and stopped at
the first Owner approval prompt without entering, fabricating, automating, or
bypassing approval. The resulting failed-at-approval targets are preserved and
must not be reused for official acceptance. No PostgreSQL approval-protected
stage, runtime start, Browser journey, Seal, or Owner acceptance was performed
by these invocation-boundary tests.

Gate A remains BLOCKED. Production remains DISABLED. Official Owner acceptance
has not been granted and must be performed separately by the Owner on fresh
targets using the final candidate.

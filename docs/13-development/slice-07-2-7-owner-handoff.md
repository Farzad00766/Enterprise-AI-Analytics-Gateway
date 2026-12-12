# Slice 07.2.7 Candidate01 owner handoff

These are future owner decisions, not authorization or executed commands. Review the
source ZIP, per-file hashes, exact Candidate05 delta, contracts, frozen Stage 09/10
evidence and offline reports first. Use the existing isolated configuration and target;
do not initialize, migrate, reset or rebuild anything.

Common PowerShell arguments for `scripts/run_slice0727_recovery.py`:

```powershell
$Common = @(
  "--reviewed-source-sha", "<Candidate01-correctiveSourceSha256>",
  "--offline-tag", "candidate01-final",
  "--quality-tag", "candidate01-final",
  "--foundation-tag", "candidate01-final"
)
$PolicyConfig = "<existing-isolated-config-path>"
```

Choose fresh tags. After each publication independently verify the report/hash before
supplying `--previous <tag> --previous-sha <sha>` to the next command:

| Stage | Additional required arguments |
|---|---|
| `review` | `--authorize-review` |
| `assess` | `--authorize-read-only --policy-config $PolicyConfig` |
| `dispose` | `--authorize-architecture-owner --accept-unresolved-attribution` |
| `approve` | `--authorize-architecture-owner --attempt-tag <full-tag> --repeat-tag <repeat-tag>` |
| `attempt` | `--authorize-architecture-owner --authorize-read-only --authorize-fixtures --policy-config $PolicyConfig`; tag must equal `<full-tag>` |
| `repeat` | Same separate authorizations as attempt; tag must equal `<repeat-tag>` |
| `result-review` | `--authorize-review` |
| `accept` | `--authorize-architecture-owner --authorize-read-only --policy-config $PolicyConfig` |

Invocation form:

```powershell
.\.venv-validation\Scripts\python.exe -B scripts/run_slice0727_recovery.py `
  --stage <stage> --tag <fresh-tag> @Common <additional-arguments>
```

The review is offline. Assessment reads both targets. Disposition is an offline,
explicit owner acceptance of the unresolved historical attribution—not a declaration
that the original preservation succeeded. Approval selects one full-attempt tag and
one repeat tag. The first executes all 214 PostgreSQL IDs; the second executes only
the two real Policy cases and preserves the canonical endpoint exactly.

Never retry a consumed execution. Stop on changed evidence, missing after-captures,
unexpected mutations, failed/skipped tests or failed repeatability. Inspect consumption
markers; do not remove or rewrite them.

After separately reviewing and accepting Stage 10, Stage 11 still requires an independent
execution decision:

```powershell
.\.venv-validation\Scripts\python.exe -B scripts/run_slice072_handoff.py `
  --stage combined --tag <fresh-combined-tag> `
  --postgresql-acceptance <stage10-acceptance-tag> --policy-config $PolicyConfig `
  --authorize-read-only --authorize-fixtures --authorize-legacy-fixture-rebuild
```

Combined runs every reviewed offline ID and all 214 PostgreSQL IDs. Existing separately
authorized Stages 12–16 follow with `--previous` linking the actual passed preceding
report. Final closeout does not imply product/production acceptance.

No command above was executed for this delivery. Stage 10 recovery and Stage 11 are not
authorized by implementation approval. Gate A remains Blocked; Production Runtime Disabled.

Use an exclusive owner window for both targets; external writes invalidate exact captures.
The checkout interlock is not a distributed database lock. Run no out-of-band fixtures
between assessment, execution, repeat, final verification and owner acceptance.

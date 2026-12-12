# Slice 07.2.7 Candidate02 owner handoff

Independent review and the existing owner decisions must precede any live
operation. Verify the Candidate02 ZIP and manifest, the exact source delta and
validation evidence, and the frozen Stage 09 and Stage 10 records. Use the
existing isolated configuration. No target creation, migration, reset, or
fixture execution is authorized by this delivery.

Use the reviewed manifest digest and these common arguments with
`scripts/run_slice0727_recovery.py`.

```powershell
$Common = @(
  "--reviewed-source-sha", "<Candidate02-correctiveSourceSha256>",
  "--offline-tag", "candidate02",
  "--quality-tag", "candidate02",
  "--foundation-tag", "candidate02"
)
$PolicyConfig = "<existing-isolated-config-path>"
```

Invoke each stage separately with a new approved tag. After review, provide
`--previous <tag> --previous-sha <independently-checked-sha>` at each step.

| Stage | Additional required arguments |
|---|---|
| `review` | `--authorize-review` |
| `assess` | `--authorize-read-only --policy-config $PolicyConfig` |
| `dispose` | `--authorize-architecture-owner --accept-unresolved-attribution` |
| `approve` | `--authorize-architecture-owner --attempt-tag <full-tag> --repeat-tag <repeat-tag>` |
| `attempt` | `--authorize-architecture-owner --authorize-read-only --authorize-fixtures --authorize-legacy-fixture-rebuild --policy-config $PolicyConfig`. Use the approved full tag. |
| `repeat` | `--authorize-architecture-owner --authorize-read-only --authorize-fixtures --policy-config $PolicyConfig`. Use the approved repeat tag. |
| `result-review` | `--authorize-review` |
| `accept` | `--authorize-architecture-owner --authorize-read-only --policy-config $PolicyConfig` |

```powershell
.\.venv-validation\Scripts\python.exe -B scripts/run_slice0727_recovery.py `
  --stage <stage> --tag <approved-tag> @Common <additional-arguments>
```

The legacy flag is exclusive to the full Stage 10 attempt. The full attempt
executes all 214 PostgreSQL cases with the unchanged authorized five-row
rebuild exception. The repeat rechecks full-attempt historical preservation
and uses its exact canonical after-capture as the read-only reference. It runs
only the two isolated Policy cases. The complete canonical capture must match
both before and after the repeat, and isolated preservation and throttle
equality still apply.

Use an exclusive owner window for both targets. Stop on any changed binding,
unexpected canonical or isolated mutation, missing capture, incomplete result,
or unauthorized consent. Keep all evidence and receipts. A consumed attempt
or repeat cannot be retried.

After separate Stage 10 acceptance and a separate Stage 11 execution decision,
use the existing Combined handoff.

```powershell
.\.venv-validation\Scripts\python.exe -B scripts/run_slice072_handoff.py `
  --stage combined --tag <fresh-combined-tag> `
  --postgresql-acceptance <stage10-acceptance-tag> --policy-config $PolicyConfig `
  --authorize-read-only --authorize-fixtures --authorize-legacy-fixture-rebuild
```

Stages 12–16 continue with the actual preceding passed report and their
existing separate authorizations. Closeout grants no production acceptance.
Gate A remains Blocked and Production Runtime remains Disabled.

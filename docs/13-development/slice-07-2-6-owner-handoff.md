# Slice 07.2.6 owner handoff

The [Architecture Owner decision](slice-07-2-6-architecture-decision.md)
authorizes offline implementation. Each future live action below requires
separate authorization after independent source review. No command in this
handoff was executed during the offline implementation.

## Provision the independent Policy target

Choose a private directory outside the review workspace and outside the
canonical fixture directory. Generate a new random administrator password into
a dedicated private file, and set `EAAG_S0726_ADMIN_FILE` to that file for
Compose. Keep the directory permissions restricted to the owner. Use a new
named volume and never copy or attach the canonical volume. The dedicated
Compose definition binds PostgreSQL 17.7 to loopback port 55436 and uses the
`eaag-s0726-policy-data` volume.

`docker compose -f infrastructure/database/testing/compose.s0726-policy.yaml up -d --wait`

In the next commands, `<config>` is a new path in that private directory,
`<admin-file>` is the isolated secret file, and `<source-sha>` is the
corrective source digest from the independently reviewed manifest. Use the
portable validation Python for each command.

1. **Initialize the fresh target.** The helper checks Docker's project label,
   image, volume and port mapping and matches the actual network connection
   to the container's PostgreSQL system identifier before creating roles.

   `python -B scripts/run_slice0726_target.py --stage initialize --config <config> --admin-file <admin-file> --reviewed-source-sha <source-sha> --authorize-owner`
2. **Apply the reviewed migration chain on that target.** The migration helper
   requires the new target marker and an empty ledger. It applies the existing
   migration files through `s072_001` and creates the historical synthetic
   support catalog. Review temporary grant removal and the resulting catalog.

   `python -B scripts/run_slice0726_target.py --stage migrate --config <config> --admin-file <admin-file> --reviewed-source-sha <source-sha> --authorize-owner`
3. **Verify the role and catalog on the isolated target.** Use a fresh output
   path. Inspect the sanitized identity and capture. Recovery assessment takes
   its own identity-bound capture and checks exact security equivalence.

   `python -B scripts/run_slice0726_target.py --stage verify --config <config> --output <fresh-verification-json> --reviewed-source-sha <source-sha> --authorize-owner`

Stop on a container, marker, server-version, role, migration, catalog, or
grant-cleanup discrepancy. Preserve the target and evidence for independent
review.

## Stage 09 recovery

Use the reviewed source digest and the passed offline evidence in every call
to `scripts/run_slice0726_recovery.py`.

```text
--reviewed-source-sha <source-sha> --offline-tag candidate04
--quality-tag candidate04 --foundation-tag candidate04
```

Use new tags. For each stage after review, supply
`--previous <previous-tag> --previous-sha <independently-checked-file-sha>`.
The original Stage 09 report stays failed.

| Separate command arguments | Owner decision and evidence |
|---|---|
| `--stage review --tag <review> --authorize-review` | Bind candidate02, all historical anchors and fresh corrective offline results. No database access. |
| `--stage assess --tag <assess> --policy-config <config> --authorize-read-only` | Take independent canonical and isolated read-only captures, and verify exact canonical retained-state equality and catalog equivalence. |
| `--stage approve --tag <checkpoint> --attempt-tag <attempt> --authorize-architecture-owner` | Approve the exact assessment, target identity, disjoint populations, and fixed attempt and component tags. This command has no fixture authority. |
| `--stage attempt --tag <attempt> --policy-config <config> --authorize-architecture-owner --authorize-read-only --authorize-fixtures` | Consume the checkpoint before execution. Verify both starts, execute the three components in one invocation, and preserve independent after-captures and diagnostics. |
| `--stage result-review --tag <result-review> --authorize-review` | Review the complete 197-case proof and both targets' evidence offline. |
| `--stage accept --tag <accept> --authorize-architecture-owner --authorize-read-only` | Require exact current equality with the canonical after-capture and record a distinct Stage 09 acceptance. |

A failed or interrupted attempt consumes its checkpoint. Stop without
replay. A new endpoint after an unsuccessful attempt requires an amended,
independently reviewed recovery decision.

## Continuation after an independently accepted Stage 09

Stage 10 remains unauthorized in this delivery. After separate approval, use
the existing handoff runner with `--stage postgresql --tag <tag>
--audit-acceptance <accept> --policy-config <config> --authorize-read-only
--authorize-fixtures --authorize-legacy-fixture-rebuild`. Combined uses
`--stage combined --previous <stage10-tag> --policy-config <config>` and the
existing separate read, fixtures, and legacy-rebuild authorizations. Both
commands require isolated target identity and exact previous isolated endpoint
and preserve separate result populations. Stage 10 exercises all 214
PostgreSQL IDs across the two targets. Combined also runs the reviewed offline
population. Each remaining stage uses its separately authorized normal
handoff and checks the predecessor history back to recovery acceptance.

Gate A remains Blocked and Production Runtime remains Disabled.

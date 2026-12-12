# Slice 07.2.5 owner-operated Attribution recovery acceptance

Independent source review and Architecture Owner approval precede any live operation. The
successful candidate11 recovery attempt has passed independent technical review. This handoff
records the Attribution acceptance and the recovery-aware continuation to Stage 08. No Stage 08
execution, PostgreSQL access, fixture execution, migration or production activation is implied
by this document.

## Common arguments

Supply the independently reviewed manifest's `bridgeSourceSha256` and the three passed offline
evidence tags in each command:

```text
--reviewed-source-sha <bridge-source-sha> --offline-tag candidate01
--quality-tag candidate01 --foundation-tag candidate01
```

## 1. Offline bridge review

Independently verify the manifest, the complete historical chain (Stages 01-06, failed
`v722-attr`, consumed Slice 07.2.3 chain and failed `v723-attempt01`, candidate11 chain and
successful `v724-attempt01`), the validation reports and companions before reviewing acceptance
intent. The command accesses no database.

```text
python -B scripts/run_slice0725_acceptance.py --stage review --tag <review-tag> --authorize-review <common-arguments>
```

## 2. Read-only owner acceptance

Separately authorize the read-only observation and the Architecture Owner attestation. Bind the
successful review record, verify the exact successful-attempt proof and exact current-state
equality, and record the acceptance.

```text
python -B scripts/run_slice0725_acceptance.py --stage accept --tag <acceptance-tag> --previous <review-tag> --previous-sha <review-file-sha> --authorize-read-only --authorize-architecture-owner <common-arguments>
```

The resulting `attribution-acceptance` record sets `attributionAccepted=true` on itself only.

## 3. Stage 08 execution (documented, not executed)

Stage 08 (`secret`) is documented but not executed here. After independent review and a separate
fixture decision, it requires the valid acceptance record and its existing read-only and fixture
execution authorization:

```text
python -B scripts/run_slice072_handoff.py --stage secret --tag <secret-tag> --recovery-acceptance <acceptance-tag> --authorize-read-only --authorize-fixtures
```

A raw recovery attempt can never satisfy `--recovery-acceptance`. Stages 09-16 continue through
the same handoff runner, tracing the recovery-aware chain through preservation and final
closeout.

## Stop conditions

Stop on any changed hash, missing or mismatched consumption marker, missing, reversed or failed
durable-latch evidence, missing owner or read-only authorization, retained endpoint drift, lost
historical commitment, or sequence rewind. Leave all evidence, both failed attempts, the
successful attempt and the consumption markers in place. Gate A remains Blocked and Production
Runtime remains Disabled.

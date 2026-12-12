# Slice 07.2.5 candidate02 owner handoff

Independent source review and Architecture Owner approval precede any live operation.
The [acceptance contract](slice-07-2-5-recovery-acceptance-contract.md) continues to
govern the successful candidate11 attempt and its retained endpoint. No operation
below was executed as part of this correction.

## Offline bridge review

Verify the candidate02 ZIP, manifest, inventory, and each of the five packaged
validation evidence hashes. Use the reviewed manifest's `bridgeSourceSha256`
and the three candidate02 evidence tags.

```text
--reviewed-source-sha <bridge-source-sha> --offline-tag candidate02
--quality-tag candidate02 --foundation-tag candidate02
```

`python -B scripts/run_slice0725_acceptance.py --stage review --tag <review-tag> --authorize-review <common-arguments>`

## Read-only owner acceptance

After separate authorization, bind the actual review report by filename and
SHA-256. Acceptance requires a fresh read-only capture equal to the pinned
successful attempt. The record carries distinct historical candidate11 and
current bridge source maps, both capture digests, and explicit owner and
read-only consent. The review and acceptance commands grant no fixture consent.

`python -B scripts/run_slice0725_acceptance.py --stage accept --tag <acceptance-tag> --previous <review-tag> --previous-sha <review-file-sha> --authorize-read-only --authorize-architecture-owner <common-arguments>`

## Continuation after an independently reviewed acceptance

Stage 08 requires separate fixture and read-only authorization. It reopens the
actual acceptance, its owner review, the original and recovery chains, both
consumption markers, and all referenced offline validation companions. Stop
on any missing artifact or mismatch.

`python -B scripts/run_slice072_handoff.py --stage secret --tag <secret-tag> --recovery-acceptance <acceptance-tag> --authorize-read-only --authorize-fixtures`

Stages 09–16 use the same handoff runner with the exact preceding tag and the
original per-stage authorizations. Audit/Policy requires read-only and fixtures.
PostgreSQL and Combined also require explicit legacy fixture rebuild consent.
Capture, Verify After, and Preservation require read-only consent. Ledger Final
requires the existing reviewed ledger no-op consent. Closeout requires review
consent. Each call is separately authorized and traverses the bound predecessor
chain back to acceptance. Preserve the full historical chain, both consumption
markers, and the successful Attribution attempt.

Gate A remains Blocked and Production Runtime remains Disabled.

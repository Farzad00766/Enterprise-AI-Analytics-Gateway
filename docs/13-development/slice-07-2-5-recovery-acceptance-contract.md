# Slice 07.2.5 Attribution recovery acceptance contract

This contract introduces a formally authorized Attribution acceptance record that connects the
successful candidate11 recovery evidence to the original Slice 07.2 validation chain, without
modifying or replacing any historical evidence. It changes no product security logic and does
not repeat Attribution recovery.

## Acceptance evidence

The successful recovery attempt is pinned by exact file hash:

`docs/slice-07-2-3-recovery-attempt-v724-attempt01.json`
SHA-256 `b0e94dd38ce79d766ae59562aada7ef8f0e27ccb2002884ed71ad610327b695a`

The approved candidate11 source digest is
`6686b009f92ed955ada7769407cfc533ea767594fc7b6cf3a6611fe5ef5efcb3`.

The acceptance mechanism binds, without modification:

- the original accepted Stages 01-06 and the frozen failed `v722-attr`;
- the consumed Slice 07.2.3 review, assessment, checkpoint, consumption marker and failed
  `v723-attempt01`;
- the candidate11 review, assessment, checkpoint, consumption marker and successful
  `v724-attempt01`.

The exact advisory-lock observation criterion, the bounded timeouts and the three preserved
security assertions remain unchanged. The observed `pollElapsedMs=31`, two samples and
`waitVisible=false` are historical diagnostics, never acceptance criteria.

## Acceptance record

A distinct evidence type `attribution-acceptance` in the distinct namespace
`docs/slice-07-2-5-live-<tag>.json` records the owner disposition. It requires explicit
Architecture Owner authorization and explicit read-only database authorization. It verifies:

- the exact successful-attempt evidence binding;
- the seven expected Attribution test identifiers all passed, with zero errors, failures or
  skips;
- the completed exact-lock observation, committed dispatch and correctly ordered durable-latch
  entered/completed evidence with no failed outcome;
- integrity-blocked contender admission and the candidate-absence and unrelated-scope
  boundaries;
- complete historical preservation proof (all row commitments, v1alpha2 commitments and the
  monotonic audit sequence);
- exact equality between the current read-only database capture and the successful attempt's
  retained after-state (revision `s072_001`, audit events/outbox 9665, claim IDs 346, integrity
  blocks 46, sequence `[9701, true]`, organizations 2160, workspaces 875, 17 full v1alpha2
  commitments).

The acceptance record sets `attributionAccepted=true` on itself only. It never authorizes or
executes Stage 08, never rewrites `v722-attr` as passed, and never removes any consumption
marker.

## Continuation integration

The normal handoff chain accepts the acceptance record only at the Attribution predecessor
boundary. Stage 08 (`secret`) requires the valid acceptance record (via `--recovery-acceptance`)
and its existing read-only and fixture execution authorization. A raw `attribution-attempt`
record can never serve as a Stage 08 predecessor. Stages 09-16 trace the recovery-aware chain by
propagating the frozen original source bindings and the original preflight/verify tags, ending at
preservation and final closeout. The original normal Attribution path remains supported where
applicable.

The bridge distinguishes the historical candidate11 source bindings (`sources`, validated against
the approved source digest) from the current bridge source bindings (`bridgeSources`, validated
against `bridgeSourceSha256`) without weakening either.

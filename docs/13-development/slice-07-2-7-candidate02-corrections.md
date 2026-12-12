# Slice 07.2.7 Candidate02 review corrections

| Finding | Correction | Offline coverage |
|---|---|---|
| R10-C01-001 | The repeat binds the full attempt and its exact after-capture to the same checkpoint. The full attempt's preservation proof still starts at the frozen canonical endpoint and applies the existing five-row exception. The Policy-only repeat separately requires exact canonical equality before and after with strict preservation. It never uses the legacy fixture rebuild path. | The actual recovery dispatch replaces five synthetic Audit intent commitments in a simulated full attempt, then completes the Policy-only repeat and validates the predecessor chain through Stage 16. The regressions reject loss of any other historical commitment and canonical mutation during repeat. |
| R10-C01-002 | The full attempt requires explicit legacy rebuild consent. The repeat and all other stages reject it. Authorization runs before input binding, target access, or consumption. Published evidence records the exact consent profile, which acceptance revalidates through the bound attempt and repeat. | Missing and inappropriate consent are rejected before source checks, target access, fixture execution, or receipt lookup. Execution proof also rejects the wrong recorded profile. |

Candidate02 retains the [Candidate01 contract](slice-07-2-7-contract.md), including
the synthetic session architecture, strict isolated preservation, exact throttle
equality, and the historical discrepancy disposition. The validation inventory
lists the original 1,047 identifiers and the new offline cases. The review
manifest contains the exact Candidate01-to-Candidate02 source fingerprint delta.
The [Candidate02 handoff](slice-07-2-7-owner-handoff-candidate02.md) provides the
independently authorized command sequence.

No live operation, disposition, or recovery execution was performed. Gate A
remains Blocked and Production Runtime remains Disabled.

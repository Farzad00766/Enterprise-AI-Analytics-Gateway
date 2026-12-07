# Product decision record — commercial entitlement options

Status: **Proposed options, no commercial licensing requirement approved**. This is VAL-018, distinct from VAL-001 third-party dependency licensing. It does not create an accepted ADR or implementation requirement.

## Decision required

Product/legal owners must choose whether entitlement management exists at all and, if so, its non-security commercial purpose. Candidate deployment, organization, feature, capacity and extension entitlements and offline signed verification require explicit approval. Alternative: no product entitlement subsystem. Another alternative is optional contractual tracking outside runtime. Mandatory external activation/telemetry/cloud license services conflict with independent on-premise/air-gapped operation and are not permitted baseline dependencies.

## Constraints if later approved

Do not conflate paid entitlement with authorization: commercial allowance never grants data access, policy bypass or a platform-admin role. Define signed offline artifact, trust/key lifecycle, expiry/grace/failure/recovery rules, customer notice and data portability without inventing grace periods. Never block audit/recovery or expose secrets through entitlement errors. Availability/legal impact must be reviewed before enforcement; no universal shutdown behavior is selected.

## Evidence and gate

No license enforcement, activation endpoint, entitlement storage or SDK dependency is implemented. Product/legal approval, approved user impact and offline signature/key/recovery tests are required before any such feature. VAL-018 is not a Phase 1 blocker while no licensing enforcement is introduced. Preserve the existing generic domain boundary only; do not build a mandatory subsystem just to fill it.

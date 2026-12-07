# ADR reconciliation — Phase 0.1

## Results

All ADR-001 through ADR-059 identifiers, titles, target files and indexed references were inspected. No missing/duplicate identifier was found. All remain in the original sequence; no extra accepted infrastructure or library decision is introduced. The [index](../adr/index.md) and validator now agree with individual statuses.

| Decision(s) | Previous | Updated | Reason / documents | Open refinements |
|---|---|---|---|---|
| ADR-036 | Proposed | **Accepted** | Explicit architectural direction accepted by Phase 0.1; definition/revision/publication/execution separation in resource-model, contracts, traceability and dependencies | Snapshot triggers, concurrency, publication transactions and storage remain VAL-015 |
| ADR-037 | Proposed | Proposed | Preserve flexible lifecycle; no uniform states imposed on all resource types | Domain-specific archive/delete/recovery semantics |
| ADR-038 | Proposed | Proposed | Direct publishing authorized with mandatory validation/security; optional configured approval | Publishing mode implementation and separation-of-duties rules |
| ADR-041 | Proposed | Proposed | Automatic revision tracking direction retained; mechanics unconfirmed | Triggers, draft edit versions, immutable snapshots and rollback |
| ADR-045 | Proposed | Proposed | Portable definitions accepted separately; package mechanics still draft, P1 import/export | Import transaction/compensation/reference/digest format |
| ADR-001..035, 039..040, 042..044, 046..059 | Accepted | Accepted | Direction unchanged; independence, analytics-only, central policy, hybrid modular architecture and Balanced MVP preserved | Technology/protocol/runtime proof remains separate |

## Traceability and history

The initialization report intentionally still records its historical Proposed status for ADR-036; it is not the current decision authority. [Current resource contract](../04-domain/resource-model.md), [Phase 1 contracts](../06-contracts/platform-foundation.md), [implementation dependencies](implementation-dependencies.md) and [traceability](../02-requirements/requirements-traceability.md) link the correction. No resource is required to have identical publication/execution records, shared database tables or mandatory approval workflow. VAL-015 remains open; accepting separation does not approve every publication/package detail.

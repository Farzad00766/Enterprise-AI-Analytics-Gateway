# Software Architecture

Status: draft engineering specification; no production implementation exists.

## Hybrid modular monolith

Management modules share deployment and selected transaction infrastructure but not unrestricted repositories. Use context-owned schemas and explicit public facades. Cross-context writes use application orchestration and after-commit events/outbox; avoid distributed transactions in P0.

## Extraction criteria

Extract only when isolation, scaling, team ownership or release pressure is demonstrated. Do not create a service per context. Query, analytical, extension and background execution already have separate process boundaries; the scheduler is similarly isolated when implemented.

See [dependency rules](../13-development/dependency-rules.md) and [ADR index](../adr/index.md).

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).

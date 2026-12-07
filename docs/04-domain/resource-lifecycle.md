# Resource Lifecycle

Status: draft engineering specification; no production implementation exists.

## Flexible behavior, not a mandatory workflow

Use Draft, Published and Archived for applicable authoring resources. Connections, jobs, installations and memberships use resource-specific state machines. No single standardized lifecycle is required for every resource.

## Publishing modes (proposed mechanics)

- Direct: an authorized publisher passes mandatory structure, dependency, policy and security checks; no required human approval.
- Validated: additionally runs configured test/quality gates.
- Governed: additionally enforces configured separation of duties and approval rules.

Organization rules may tighten workspace preferences. No mode can disable mandatory invariants. Approval is optional unless configured, never universally required. Published snapshots remain immutable; archive removes availability but respects audit/history retention. Review [ADR-037](../adr/ADR-037-flexible-resource-lifecycle.md) and [ADR-038](../adr/ADR-038-configurable-publishing-policies.md) before implementing mechanics.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).

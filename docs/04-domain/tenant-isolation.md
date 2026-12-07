# Tenant Isolation

Status: draft engineering specification; no production implementation exists.

## Initial isolation model

Dedicated platform and PostgreSQL instance per enterprise customer; logical organizations and workspaces inside that deployment. Organization-scoped resources have explicit controlled grants. Apply app authorization plus database isolation controls such as organization/workspace predicates and PostgreSQL RLS where applicable. Runtime roles must not bypass RLS; session/pool reset and transaction-local context need adversarial tests.

## Complete isolation surface

Scope metadata rows, analytical tables/files, cache keys, object prefixes/encryption context, queue messages, job leases, worker environment, secrets, logs, audit partitions, conversations, results and events. Prefixes alone are not authorization. Revalidate scope on every dequeue, reference resolution and delivery.

## Future

Repository/storage ports can select dedicated tenant storage and distributed processing without changing domain semantics. See [tenant security](../08-security/tenant-security.md).

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).

## Phase 0.1 refinement

Verified TenantContext and explicit platform scope prevent missing scope from becoming authority; current membership/policy rechecks cover HTTP, MCP, jobs, assistants, extensions and events. See [authoritative details](../06-contracts/tenant-context.md).

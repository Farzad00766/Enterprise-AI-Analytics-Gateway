# Data Plane

Status: draft engineering specification; no production implementation exists.

## Owned responsibilities

Source connectivity, pushdown/federated execution, computation, analytical DAGs, statistics/ML, approved plugin execution, local analytical storage, materialization/snapshots, cache, result validation and enforcement are data-plane capabilities.

## Authority limits

Accept only scoped, versioned, replay-aware jobs from authenticated control/protocol hosts. Resolve short-lived capability handles; independently enforce source, row/column, resource and output constraints. Runtime cannot update arbitrary management state; report progress/result through execution/result ports.

## Routing

The first release has one authorized processing environment. Future plane registration advertises engines, region/classification, quotas and contract versions. A router must not move data merely because a faster engine is available.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).

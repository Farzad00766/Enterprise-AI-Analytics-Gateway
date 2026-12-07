# Capacity Planning

Status: draft engineering specification; no production implementation exists.

## Required workload model

Collect permitted source count/types, table sizes, query shapes/selectivity, concurrent identities, pipeline width, row/byte output, retention/materialization, LLM call limits and backup windows. Classify live-source versus managed-storage work and identify locality restrictions.

Benchmark native pushdown, cancellation, large joins, queue saturation and isolated concurrent tenants on a named reference environment. Record p50/p95/p99 latency, throughput, memory/CPU/disk/network and source load without publishing universal targets. Operator-approved production SLOs and RPO/RTO are blocking open issues before release.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).

## Phase 0.1 refinement

Reference profiles must record CPU architecture/core count, memory/disk/network, OS/container/runtime/source versions and locality. Generate deterministic synthetic banking/metadata distributions without claiming representative customer scale until reviewed. Measure concurrent users and jobs across discovery, semantic/SQL, DAG, MCP and optional AI workloads; record platform admission/queue/source/LLM time separately, percentiles, CPU/memory/storage/network, saturation/retry/cancel/cleanup and fairness. Targets need product/operator approval; see [SLO model](service-level-objectives.md) and POC-01/10 in [validation planning](technical-validation-plan.md).

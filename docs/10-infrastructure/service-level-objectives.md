# Service Level Objectives and measurement model

Status: proposed measurement definitions; **no numeric production SLO is approved**. VAL-011 remains open.

| SLI | Measurement and boundary | Candidate objective definition / exclusions |
|---|---|---|
| Platform availability | Successful authorized health/management probes divided by eligible probes | Deployment-specific target/window to approve; planned maintenance policy explicit |
| Authentication availability | Successful valid local/approved OIDC login/token validations | Separate platform failures from external IdP outage; invalid credentials are not availability failures |
| API latency | Time from authenticated ingress to response by operation/outcome | Approved percentile/window by operation class; no blending giant analytics with metadata CRUD |
| Query admission latency | Valid request receipt to durable accepted/denied/queued state | Measure platform normalization/policy/planning overhead separately |
| Analytical execution latency | Accepted job to terminal state, plus source/engine wait breakdown | Workload/source class-specific objectives, not a universal database query promise |
| Job queue latency | Durable queued timestamp to valid worker claim | Measure saturation/capacity independently of execution time |
| Analytical result durability | Authorized retained result manifests/artifacts verified through read/restore | Retention and permitted-cache semantics distinct from durable managed artifacts |
| Metadata durability | Committed configuration/revision records verified after failure/restore | Approved data-loss/recovery objective, not assumed zero loss |
| Audit durability | Protected effects with durable intent and recoverable terminal evidence | Mandatory guarantees and loss/gap alerts; cannot substitute debug logs |
| Error rate | Eligible valid requests/jobs by classified failure code | Separate policy denial/client invalidity/source/LLM from internal failure |
| Resource saturation | Worker/broker/state/storage queue, CPU, memory, disk, network and admission rejection | Approved workload capacity thresholds and operator response |

Define eligible requests, measurement source, sampling, clock consistency, aggregation windows, maintenance/exclusion policy and telemetry locality. Candidate rolling windows/error budgets remain TBD until product/operator approval; no numerical availability, percentile, recovery or capacity claim is made. Per-customer on-premise hardware/source/IdP/LLM availability changes achievable targets.

Alerts have named accountable operator/security roles, runbook, severity, escalation and incident review. Burn-rate/error-budget policy must be approved with recovery/capacity objectives. Track external source/LLM timing separately so platform overhead is measurable and provider/source outages do not silently disappear from customer-facing status. VAL-010 benchmark evidence and VAL-014 restore rehearsal inform, but do not automatically approve, production SLOs.

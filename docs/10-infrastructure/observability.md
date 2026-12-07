# Observability

Status: draft engineering specification; no production implementation exists.

## Signals and access

OpenTelemetry traces and Prometheus/Grafana are candidates for execution duration, queue depth, denial/failure/cancellation counts, quota saturation and runtime health. Trace IDs correlate audit without copying rows, prompts, SQL parameters or secrets. Avoid tenant/user/source names as public metric labels.

Telemetry obeys classification/locality, retention and read authorization. Separate audit durability from best-effort debug signals. Detect policy/audit outage, worker lease loss, cleanup backlog and artifact storage failures. SLO alert thresholds depend on approved workload targets, not guessed constants.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).

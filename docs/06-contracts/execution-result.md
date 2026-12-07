# Execution Result

Status: draft engineering specification; no production implementation exists.

## Runtime completion contract

Workers return job/attempt ID, terminal state, typed output/artifact references, timing, safe error/quality information and provenance. Execution Management verifies lease/attempt freshness before accepting completion; duplicate or late completions cannot replace an accepted result.

Result Management assembles the [common envelope](result-envelope.md), validates output against the planned schema and applies output policy. A succeeded computation can still fail delivery authorization; never treat execution success as permission to expose bytes. Failed/cancelled executions must not include protected partial rows unless a separately authorized partial-result policy permits them.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).

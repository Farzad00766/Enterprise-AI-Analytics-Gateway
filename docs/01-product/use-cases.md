# Use Cases

Status: draft engineering specification; no production implementation exists.

## Core journeys

UC-01: an authorized administrator creates organization/workspace membership; a data engineer connects a read-only database and discovers only permitted metadata.

UC-02: an analyst visually models entities and business metrics, validates joins/grain, runs semantic or permitted SQL queries and inspects governed results.

UC-03: an analyst builds a typed DAG, executes it and publishes a pinned analytical tool to a logical endpoint. An external client discovers only allowed tools and invokes with its own authority.

UC-04: a user configures an optional specialized assistant, asks a question and receives a cited analytical result, table and chart. Provider unavailability does not disable UC-01 through UC-03.

UC-05 (P1/P2): authorized BI refresh, scheduled evaluation and event delivery use separate export/monitoring grants. External action after an event is outside this product.

Each journey's release assertions and denial cases are in [MVP acceptance](../12-mvp/mvp-acceptance-criteria.md).

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).

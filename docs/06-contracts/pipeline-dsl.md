# Pipeline DSL

Status: draft engineering specification; no production implementation exists.

## Typed DAG

The [pipeline schema](../../schemas/pipeline/pipeline.schema.json) declares nodes, named port edges, parameter schema and execution limits. Each P0 node type has a closed configuration schema; code/URL/shell nodes do not exist. Schema validation must be followed by unique-ID, edge existence, cycle, port/type, join/grain and policy checks.

DatasetInput/SemanticQuery/MetricInput produce datasets; Filter/SelectColumns/Join/Aggregate/Sort/Calculate transform them; Chart produces a visualization artifact; StructuredOutput produces governed structured data. Join requires left/right inputs. Graph layout is UI metadata, not execution order. Parameters bind only schema-approved values, not node code. See [example](../../examples/pipelines/sales.json).

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).

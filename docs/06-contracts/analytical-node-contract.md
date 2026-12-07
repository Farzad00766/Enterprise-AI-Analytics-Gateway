# Analytical Node Contract

Status: draft engineering specification; no production implementation exists.

## Node descriptor and execution port

Each node declares stable nodeType/version, typed named inputs/outputs, closed configuration schema, supported analytical capabilities, required permissions, CPU/memory/time limits, execution/cancellation contract and error behavior. Runtime validates configured type and input schemas before scheduling; capabilities are enforced by broker/sandbox.

Execute accepts scoped dataset handles, bound parameters and cancellation token and yields typed dataset/artifact handles plus quality metadata. No node receives ambient platform credentials or unrestricted network/shell. Required input failure cancels dependent nodes; permitted best-effort nodes must label incomplete output. Contract tests cover schema mismatch, nulls, joins, cancellation and resource denial.

## Initial node registry contract

All nodes require `analytics.execute` plus transitive source permissions. Limits are inherited by the whole job and bounded per node; fan-out cannot multiply the caller's quota. These are minimum behaviors, not implemented algorithms.

| Node type | Inputs → outputs | Configuration / additional rights | Failure and type invariants |
|---|---|---|---|
| DatasetInput | none → dataset | pinned datasetRef; dataset.read | Missing/foreign dataset denies; no implicit materialization |
| SemanticQuery | none → dataset | semantic query DSL; source/model/metric read | Preserve revisions and row/column obligations |
| MetricInput | none → dataset | metricRef and execution bindings | Declared dimensions/grain determine output schema |
| Filter | dataset → dataset | typed attribute predicates | Unknown/masked-for-filter columns or incompatible scalar types reject |
| SelectColumns | dataset → dataset | ordered allowed column names | No duplicate/unknown columns or recovery of dropped protected fields |
| Join | left dataset, right dataset → dataset | inner/left and typed keys | Check comparable keys, grain/cardinality, name collisions, memory and transfer rights |
| Aggregate | dataset → dataset | groupBy, operation, attribute, alias | Explicit null/empty-set semantics; deny unsupported types rather than silently cast |
| Sort | dataset → dataset | allowed field and direction | Stable tie handling for paging; cannot use denied columns |
| Calculate | dataset → dataset | typed arithmetic operands and output alias | No arbitrary code; define null/overflow/divide-by-zero policy |
| Chart | dataset → visualization artifact | approved chart type and x/y fields | Govern chart payload identically to table; no hidden full dataset |
| StructuredOutput | dataset → structured analytical data | selected output columns | Validate planned schema and enforce output limits/masking |

Initial configuration examples are closed minimal drafts. Rich expression trees, join-collision naming, numerical edge semantics and chart-to-dashboard publication require explicit contract review before enabling those shapes.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).

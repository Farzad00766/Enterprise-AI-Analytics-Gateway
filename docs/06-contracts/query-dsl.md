# Query DSL

Status: draft engineering specification; no production implementation exists.

## Semantic request

The [query schema](../../schemas/query/semantic-query.schema.json) includes semantic revision, metric revisions, dimensions, typed filters, optional sorting, bounded limit and quality policy. All references must be compatible and currently authorized. Bind values rather than interpolate expressions. Logical validation checks types, attribute scope, aggregation and sort fields.

Direct SQL is a separate API request variant with dialect, connection revision, SQL text, typed bound parameters and limits. It uses the same policy/planning/result architecture, but has no arbitrary SQL field in the semantic DSL. AST validation and safe-function policies are mandatory. Cross-source federation and time-range expression extensions remain validation items.

## Dedicated governed query contracts

[Governed query definitions](../../schemas/query/governed-query.schema.json) contain DirectSQLRequest, typed Parameter, internal ExecutionContext and ValidationResult. SQL sourceRef is a pinned connection/governed dataset, dialect is postgresql/tsql/oracle, parameters carry product logical types, requested limits include rows/bytes/timeout, executionMode is sync/async and output is the common envelope. User limits only tighten server policy; effective limits are minima/intersections and never client authority. Parameter names are bound through dialect adapters, not SQL text replacement. Unique parameter names, completeness/type consistency and statement safety require semantic validation.

ExecutionContext binds verified TenantContext, separate runtime principal, environment, audience/expiring capability, decision reference, source revisions and deadline. It is internal and never accepted from an untrusted public body. ValidationResult reports safe diagnostics, resolved revisions and required obligations; a true flag does not replace execution-time authorization.

## SQL rejection rules

Exactly one permitted read-only AST statement; recursively restrict CTEs/subqueries/functions/views. Deny DDL/DML, procedures, side-effecting functions, unsafe extension loading, file/network functions, database links, linked-server/open-rowset-like escapes, temporary objects and multi-statements unless an explicitly reviewed analytical-safe capability exists (none implied in P0). SELECT is not inherently safe. Driver credentials are independently verified read-only, with dialect-specific cancellation/timeout and bytes/row enforcement.

If predicates/masks/column restrictions cannot be enforced across aliases, joins, views, nested queries, aggregation or derived expressions, reject before execution. Explain/preview/history cannot bypass metadata disclosure. Unsupported dialect/operators/types reject, never fall back to ungoverned native SQL. Cross-source movement requires the [capability matrix](../10-infrastructure/technical-validation-plan.md#cross-source-capability-matrix); source writes and unrestricted replication remain forbidden.

Both semantic and SQL requests normalize into the same product-owned logical plan, mandatory obligations, engine capability/routing plan and governed result path. No public object references SQLAlchemy, DuckDB, Polars, Ibis or SQLGlot internals.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).

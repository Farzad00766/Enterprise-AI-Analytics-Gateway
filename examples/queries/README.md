# Governed query contract fixtures

`direct-sql.json` is a synthetic bound request for a read-only aggregate, not proof that the statement is safe in a particular driver/dialect. Internal execution context binds a verified requester separately from workload identity; it must not be copied into an untrusted public request to obtain authority. ValidationResult is a draft output contract, not an actual parser/planner result.

Malformed dialect/limits and inconsistent result examples are structurally rejected using [the example map](../schema-map.json). Actual AST restrictions, side-effecting functions, row/column rewrites, cancellation and authorization remain [VAL-004/006/009](../../docs/13-development/technical-validation-coverage.md) gates. No SQL or analytical execution is performed by these examples.

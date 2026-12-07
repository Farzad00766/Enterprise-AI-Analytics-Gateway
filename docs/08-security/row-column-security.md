# Row Column Security

Status: draft engineering specification; no production implementation exists.

## Data filtering

Compile row predicates and column grants into the effective logical plan before execution and any intermediate materialization. Native SQL policy injection must cover aliases, joins, CTEs, subqueries and views for each supported dialect. If reliable rewriting/enforcement cannot be proven, deny that SQL shape. Recheck schema and output columns before delivery.

## Enforcement owner

The owning context implements the policy enforcement point; central Governance owns decision semantics and operators own deployed isolation. Protocol/UI checks supplement but never replace execution and output controls.

## Required verification

Test joins, nested queries, aggregates, inferred restricted columns and source views; masked/denied columns must not leak via predicates, sort or errors.

## Review gate

Use [security requirements](../02-requirements/security-requirements.md) and record unproven adapter behavior in the [validation register](../13-development/open-issues-and-validation.md). No control is reported as implemented by this document.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).

# Query Security

Status: draft engineering specification; no production implementation exists.

## Read-only SQL defense

Parse dialect-aware ASTs, enforce one approved read-only statement, bind typed parameters and allowlist functions/sources/operators. Deny DDL/DML, procedures, transaction escape, side-effecting SELECT/functions, file/network access and multi-statements. Use source read-only accounts plus AST and runtime controls; keyword filtering is insufficient. Enforce rows/time/cost/memory and output policies. Direct SQL is disabled by default for external AI.

## Enforcement owner

The owning context implements the policy enforcement point; central Governance owns decision semantics and operators own deployed isolation. Protocol/UI checks supplement but never replace execution and output controls.

## Required verification

Test comment/encoding tricks, nested writes/CTEs, unsafe UDFs, SQL injection, COPY/export functions, multi-statements and cancellation for PostgreSQL, SQL Server and Oracle individually.

## Review gate

Use [security requirements](../02-requirements/security-requirements.md) and record unproven adapter behavior in the [validation register](../13-development/open-issues-and-validation.md). No control is reported as implemented by this document.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).

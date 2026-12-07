# Development Standards

Status: draft engineering specification; no production implementation exists.

## Change unit

Identify context, requirement IDs, contracts and acceptance tests before implementation. Keep changes phase-scoped and reviewable. Use English technical identifiers and explicit error/result types. Validate input, scope and output; handle cancellation and idempotency at effect boundaries.

No dependency is approved merely by appearing in the stack baseline. Pin reviewed versions and provenance after PoCs. Run applicable tests and foundation validation, report actual commands/results/skips, and update docs/ADRs/traceability together. No agent may commit or push; users run their own PowerShell Git commands if needed.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).

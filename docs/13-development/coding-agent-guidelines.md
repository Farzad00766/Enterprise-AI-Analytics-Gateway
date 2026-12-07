# Coding Agent Guidelines

Status: draft engineering specification; no production implementation exists.

## Mandatory agent behavior

The root [AGENTS.md](../../AGENTS.md) is authoritative. Read architecture/specs/ADRs, identify ownership, implement only the requested phase and preserve user work. Never commit or push; provide PowerShell commands for the user if asked. Never bypass policy, add mandatory Oracle AI/LLM dependencies, couple domain to engines or load unrestricted plugins.

Report modified files, requirement IDs, actual executed tests and unresolved questions. Do not label drafts/fixtures as implemented features, installed infrastructure or verified compatibility. Raise conflicts through an ADR/open issue instead of silently changing scope.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).

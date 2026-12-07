# Typescript Standards

Status: draft engineering specification; no production implementation exists.

## UI implementation constraints

Use strict TypeScript with explicit API DTOs, discriminated request/result states and no `any` at security boundaries. Feature folders align with contexts. Canonical semantic/pipeline DSL differs from editor/React Flow state; validate server round trips.

Do not store secrets or sensitive result/conversation caches in persistent browser storage by default. Cancel/clear state on scope change, handle optimistic conflicts and render untrusted content safely. Vitest/Playwright tests cover keyboard access, server denials and stale/partial labels. Runtime/tool versions remain provisional.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).

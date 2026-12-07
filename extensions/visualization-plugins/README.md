# Visualization Plugins

## Purpose and responsibilities

Visualization extensions consume already governed chart/result payloads, not raw source access. Validate rendering contracts, escaping, accessibility and artifact export. Browser components cannot receive secrets or independently fetch protected datasets; network/custom JavaScript capabilities require explicit isolation review.

Approved versioned extension artifacts. The owner must validate inputs, maintain scoped identity and expose only reviewed public interfaces.

## Dependency boundaries

Allowed: extension-sdk and category SDK. Forbidden: ambient application privileges. A directory is not automatically an independently deployed service or a public API.

## Expected implementation structure

manifest, contracts, sandbox tests and signed artifacts. Introduce executable files only in the approved implementation phase, accompanied by tests, ownership and requirement references.

## Implementation status

First-party SQL connectors P0; BI P1; marketplace/packs P2. No production implementation exists here.

## Specification and acceptance

Read [the relevant specification](../../docs/05-subsystems/extension-framework.md) and [dependency rules](../../docs/13-development/dependency-rules.md). Review must demonstrate no cross-context state access, no implicit tenant authority and no unauthorized outbound data flow.

# LLM Providers

## Purpose and responsibilities

Provider adapters normalize approved hosted, OpenAI-compatible, enterprise or local models through ai-provider-sdk. They receive only authorized context and brokered credential resolution. A model tool proposal is not an execution grant; provider availability is never required for non-AI analytics.

Approved versioned extension artifacts. The owner must validate inputs, maintain scoped identity and expose only reviewed public interfaces.

## Dependency boundaries

Allowed: extension-sdk and category SDK. Forbidden: ambient application privileges. A directory is not automatically an independently deployed service or a public API.

## Expected implementation structure

manifest, contracts, sandbox tests and signed artifacts. Introduce executable files only in the approved implementation phase, accompanied by tests, ownership and requirement references.

## Implementation status

First-party SQL connectors P0; BI P1; marketplace/packs P2. No production implementation exists here.

## Specification and acceptance

Read [the relevant specification](../../docs/05-subsystems/extension-framework.md) and [dependency rules](../../docs/13-development/dependency-rules.md). Review must demonstrate no cross-context state access, no implicit tenant authority and no unauthorized outbound data flow.

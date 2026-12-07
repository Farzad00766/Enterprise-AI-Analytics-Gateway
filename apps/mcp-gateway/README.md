# MCP Gateway

## Purpose and responsibilities

MCP protocol adapter over governed tool services. The owner must validate inputs, maintain scoped identity and expose only reviewed public interfaces.

## Dependency boundaries

Allowed: application tool/execution ports and contracts. Forbidden: direct source access, policy bypass and hardcoded business tools. A directory is not automatically an independently deployed service or a public API.

## Expected implementation structure

src/eaag_mcp_gateway/{transport,identity,handlers}. Introduce executable files only in the approved implementation phase, accompanied by tests, ownership and requirement references.

## Implementation status

P0; deployment may colocate protocol adapters without merging runtime authority. No production implementation exists here.

## Specification and acceptance

Read [the relevant specification](../../docs/05-subsystems/mcp-gateway.md) and [dependency rules](../../docs/13-development/dependency-rules.md). Review must demonstrate no cross-context state access, no implicit tenant authority and no unauthorized outbound data flow.

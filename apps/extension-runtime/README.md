# Extension Runtime

## Purpose and responsibilities

Capability-restricted executable extension host. The owner must validate inputs, maintain scoped identity and expose only reviewed public interfaces.

## Dependency boundaries

Allowed: extension-sdk contracts and brokered capability APIs. Forbidden: unrestricted filesystem/network and raw source credentials. A directory is not automatically an independently deployed service or a public API.

## Expected implementation structure

src/eaag_extension_runtime/{host,broker,sandbox}. Introduce executable files only in the approved implementation phase, accompanied by tests, ownership and requirement references.

## Implementation status

Isolation design gate before any executable extension; third-party installation P2. No production implementation exists here.

## Specification and acceptance

Read [the relevant specification](../../docs/05-subsystems/extension-framework.md) and [dependency rules](../../docs/13-development/dependency-rules.md). Review must demonstrate no cross-context state access, no implicit tenant authority and no unauthorized outbound data flow.

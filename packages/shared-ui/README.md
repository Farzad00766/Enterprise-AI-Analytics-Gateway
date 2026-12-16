# Shared Ui

> User-facing product brand: **ORACLE NEXUS** (short **NEXUS**); EAAG remains the internal engineering identifier (BRAND-001). Central brand constants live in `src/brand.ts`; the `Brand`/`BrandMark` components are exported from this package.

## Purpose and responsibilities

Accessible presentational components and design tokens. The owner must validate inputs, maintain scoped identity and expose only reviewed public interfaces.

## Dependency boundaries

Allowed: React and approved UI dependencies. Forbidden: framework/ORM/engine/provider imports in pure models; application internals from other contexts. A directory is not automatically an independently deployed service or a public API.

## Expected implementation structure

src/eaag_shared_ui/ with explicit public ports; shared-ui uses src/components and tokens. Introduce executable files only in the approved implementation phase, accompanied by tests, ownership and requirement references.

## Implementation status

The current [27-component Studio](../../docs/13-development/fp-003-component-studio.md)
maintains source-owned adaptations and explicit supported/intended-use mapping.
Studio examples are never operational telemetry; reusable components accept only
presentation data and cannot grant identity, tenant or management authority.

FP-003 presentation implementation is explicitly Owner engineering-accepted within
controlled development; [acceptance and limitations](../../docs/13-development/fp-003-owner-engineering-acceptance.md).
Production remains disabled. The Studio and shared-ui catalogue are mandatory
inspection/reuse references for future frontend packages; document a gap before
proposing alternatives. The original scaffold description above is historical.

FP-003 adds maintained React presentation components and EAAG tokens.
Selected source-owned Velora components live under `src/velora`, with unchanged
registry snapshots, MIT notice and explicit adaptations. See
[Velora integration](../../docs/13-development/fp-003-velora-integration.md).
They consume presentation props only and perform no backend or tenant-policy work.

The Owner's [24-component extension](../../docs/13-development/fp-003-velora-catalogue.md)
adds the optional `@eaag/shared-ui/velora-catalogue` entrypoint so catalogue-only
sources and table dependencies need not load on the System Health route.

## Specification and acceptance

Read [the relevant specification](../../docs/09-frontend/design-system.md) and [dependency rules](../../docs/13-development/dependency-rules.md). Review must demonstrate no cross-context state access, no implicit tenant authority and no unauthorized outbound data flow.

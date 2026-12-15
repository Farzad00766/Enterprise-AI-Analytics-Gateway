# Coding agent instructions

This repository is an engineering foundation, not a working product. Implement only the explicitly requested phase after review.

## Required workflow

1. Read [architecture](docs/03-architecture/architecture-overview.md), relevant subsystem specifications, and applicable [ADRs](docs/adr/index.md) before changes.
2. Identify the owning bounded context, aggregate, contracts and requirement IDs. Respect [dependency rules](docs/13-development/dependency-rules.md).
3. Preserve Analytics-Only boundaries: no arbitrary shell/HTTP execution, operational source writes or general-purpose automation.
4. Enforce identity, organization/workspace isolation and policy at every entry point and execution boundary. Never bypass the policy engine or treat UI checks as enforcement.
5. Keep domain code independent of frameworks, ORM, protocols, execution libraries and LLM providers. No mandatory Oracle AI dependency.
6. Use explicit ports for cross-context access; never read another context's tables directly. Avoid premature microservices and unapproved dependencies.
7. Never expose raw secrets, include them in logs/configuration exports, or give plugins unrestricted execution or source credentials.
8. Follow versioned contracts; add security-critical tests including denied and cross-tenant cases. Maintain requirements traceability and documentation.
9. Propose/update ADRs for architectural changes. Distinguish accepted direction from proposed mechanics and unverified technology choices.
10. Do not silently change approved scope or product boundaries. Record unresolved questions in the [validation register](docs/13-development/open-issues-and-validation.md).
11. Never report unfinished features as implemented or unexecuted tests as passed. Report actual commands, results and limitations.
12. Preserve existing user-authored files and modifications, especially `resources/images/`. Investigate before replacing anything.
13. **Never execute `git commit` or `git push`.** If needed, provide PowerShell commands for the user to run. Do not stage files unless explicitly requested.

## Accepted frontend foundation and reuse

FP-003 has explicit bounded [Owner engineering acceptance](docs/13-development/fp-003-owner-engineering-acceptance.md).
Before frontend work, inspect the development-only Component Studio
(`/__dev/components`), its [adoption map](apps/web-console/src/features/design-system/catalogue.ts)
and [shared-ui](packages/shared-ui/README.md). Reuse EAAG components, the complete
27-component Velora selection, semantic tokens and approved Pencil reference before
introducing alternatives. Record a concrete gap and obtain required dependency/material
design approval first. Preserve localization, RTL/LTR, themes, accessibility, reduced
motion, source/license provenance and product/Studio isolation. Studio examples do
not authorize protected effects or future packages. Gate A BLOCKED; Production DISABLED.

## Foundation checks

Run `python scripts/validate_foundation.py`. This validates documentation and draft contracts only, not production behavior. No dependencies, network services or infrastructure should be installed merely to populate scaffolding.

## Phase 0.1 hardening constraints

Use the [portable validation environment](CONTRIBUTING.md) and require both JSON Schema and OpenAPI checks for contract changes. The default report is `docs/hardening-validation-results.json`; never overwrite historical `docs/validation-results.json` or `docs/initialization-report.md`. Do not rerun the one-shot initializer over refined documentation.

ADR-036 architectural separation is Accepted; ADR-037/038/041/045 detailed mechanics remain Proposed. Read [Phase 1 contracts](docs/06-contracts/platform-foundation.md), [implementation specification](docs/13-development/phase-01-platform-foundation.md), [backlog](docs/13-development/phase-01-backlog.md) and [readiness gates](docs/13-development/readiness-gates.md). Pure domain/fake-port work differs from security adapter implementation and protected runtime enablement. VAL-006/013/016/017 remain mandatory effect/credential/bootstrap/audit validation gates; schema/document existence cannot bypass them. No production implementation starts automatically after documentation hardening.

## Approved Feature Package workflow

Read the [approved product definition](docs/01-product/first-release-product-definition.md), [roadmap decisions](docs/13-development/product-roadmap-decisions.md), applicable ADRs and the [Feature Package backlog](docs/13-development/feature-package-backlog.md). Verify the latest explicitly accepted baseline before work. Implement only the approved Feature Package, reuse domain and application components, and integrate backend/API/frontend where the package needs them.

Follow the [three validation levels](docs/13-development/rapid-feature-development.md). Resolve routine implementation, build, lint and test failures within scope, run targeted development checks, and report failures and unexecuted checks. Protect migrations, historical evidence, isolation, Policy, Audit and Secret boundaries. Stop on unexpected protected effects or material architecture conflicts. Never claim Owner acceptance or perform unauthorized protected operations. Existing stricter review, validation and Git restrictions continue to apply.

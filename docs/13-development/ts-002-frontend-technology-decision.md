# TS-002-D01 — Frontend Foundation Technology Selection

- **Feature Package:** EAAG-FP-003
- **Related Decision:** RD-P07-A01
- **Status:** OWNER_APPROVED (2026-12-15)

The following technologies are selected as the foundation of the EAAG user interface:

- React 19
- TypeScript
- Vite 8
- shadcn/ui
- Tailwind CSS 4
- React Router 7
- i18next and react-i18next
- Lucide React
- Radix UI Primitives, scoped to the components in use
- Vitest and Testing Library

The dedicated EAAG Design System and the Pencil design documentation remain the
product design reference. Velora UI remains the visual and interaction reference.

Ant Design and its related dependencies are not installed in FP-003.

## Authorization and conditions

Codex is authorized to review, pin and install the exact compatible versions of the
technologies above, the required direct and indirect dependencies, development and
test tooling, and appropriately licensed local assets.

Installation is conditional on compatibility, license, package provenance and
security-advisory review, and on producing a reproducible lockfile.

Out of scope for this authorization: a repository-wide Node.js environment change,
installation of unrelated dependencies, use of components with unclear licensing,
changes to the accepted Backend, or activation of protected operations.

## Traceability

Current Owner completion instruction confirms TS-002-D02 (reviewed Motion),
TS-002-D03 (complete selected Velora/necessary component dependencies) and
TS-002-D04 (exact isolated official Node 26.15.0 LTS acquisition) OWNER_APPROVED.
Conditions and actual toolchain/source checks:
[Complete Component Studio](fp-003-component-studio.md).
No system-wide Node change or protected operation is included.

This decision resolves TS-002 and amends RD-P07 (see the FP-003 amendment note in
[product-roadmap-decisions.md](product-roadmap-decisions.md)). The dependency
inventory and compatibility findings are recorded in
[fp-003-technology-assessment.md](fp-003-technology-assessment.md).

Gate A remains Blocked and Production Runtime remains Disabled.

## Final bounded dispositions

The Product Owner's explicit FP-003 engineering acceptance records these final
dispositions, not a new dependency installation authorization:

| Decision | Final disposition | Accepted boundary |
|---|---|---|
| TS-002-D01 | OWNER_APPROVED; delivered and engineering-accepted | React/TypeScript/Vite, shadcn/Radix, Tailwind 4, routing, i18n and recorded test tooling |
| TS-002-D02 | OWNER_APPROVED; delivered and engineering-accepted | Motion 15.0.2 with inherited/OS reduced motion and bounded opt-in decoration |
| TS-002-D03 | OWNER_APPROVED; delivered and engineering-accepted | 27 actual source-owned Velora components, official snapshots/MIT notices, necessary reviewed dependencies including TanStack React Table 8.21.3; development-only Studio |
| TS-002-D04 | OWNER_APPROVED; delivered and engineering-accepted | Exact isolated official Node 26.15.0 LTS / npm 11.21.3; no system install or persistent PATH change |

[Formal acceptance and accepted limitations](fp-003-owner-engineering-acceptance.md)
preserves ZIP/standalone executable and date discrepancies, unverified PGP,
harmless duplicate `@theme` warning and differing gzip measurement methods.
TS-002 is complete for FP-003, not a global closure of VAL-001/002 or approval
of future dependencies, protected paths, FP-004 or production.

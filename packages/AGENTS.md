# Packages agent scope

The root [AGENTS.md](../AGENTS.md) applies, including the prohibition on commit and push.

Before implementation read each directory README and owning subsystem. Keep domain and planning models pure, use ports for external effects, and do not import application hosts.

Add dependency-boundary and tenant-denial tests for every new entry point. Schemas, capability manifests and UI visibility are not substitutes for runtime policy enforcement. No dependencies may be acquired merely to populate scaffolding.

For frontend/shared-ui work, the accepted [Component Studio](../docs/13-development/fp-003-component-studio.md),
`apps/web-console/src/features/design-system/catalogue.ts` and existing
`packages/shared-ui/src/components`, `src/velora` and `src/tokens.css` are mandatory
references. Inspect and reuse them before adding another primitive/library;
document a concrete gap and seek required approval first. Preserve 27-component
coverage, official snapshots/MIT provenance, presentation-only props, semantic
tokens, localization, RTL, reduced motion and product/Studio separation.

# Apps agent scope

The root [AGENTS.md](../AGENTS.md) applies, including the prohibition on commit and push.

Before implementation read each directory README and owning subsystem. Application hosts compose adapters and must not own business invariants or run risky work in management request handlers.

Add dependency-boundary and tenant-denial tests for every new entry point. Schemas, capability manifests and UI visibility are not substitutes for runtime policy enforcement. No dependencies may be acquired merely to populate scaffolding.

Frontend tasks must first inspect the accepted [Component Studio](../docs/13-development/fp-003-component-studio.md),
its `apps/web-console/src/features/design-system/catalogue.ts` adoption map and
`packages/shared-ui/src` public components. Reuse shared controls and the 27
source-owned Velora components with EAAG tokens before proposing new components.
Keep demonstrations development-only; preserve RTL, themes, accessibility,
reduced motion, provenance and product build isolation. Explain an existing-component
gap before requesting dependencies. FP-003 acceptance does not start FP-004.

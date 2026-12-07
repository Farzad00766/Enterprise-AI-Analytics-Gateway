# Apps agent scope

The root [AGENTS.md](../AGENTS.md) applies, including the prohibition on commit and push.

Before implementation read each directory README and owning subsystem. Application hosts compose adapters and must not own business invariants or run risky work in management request handlers.

Add dependency-boundary and tenant-denial tests for every new entry point. Schemas, capability manifests and UI visibility are not substitutes for runtime policy enforcement. No dependencies may be acquired merely to populate scaffolding.

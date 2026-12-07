# Packages agent scope

The root [AGENTS.md](../AGENTS.md) applies, including the prohibition on commit and push.

Before implementation read each directory README and owning subsystem. Keep domain and planning models pure, use ports for external effects, and do not import application hosts.

Add dependency-boundary and tenant-denial tests for every new entry point. Schemas, capability manifests and UI visibility are not substitutes for runtime policy enforcement. No dependencies may be acquired merely to populate scaffolding.

# Repository Structure

Status: draft engineering specification; no production implementation exists.

## Root structure

apps contains composition hosts and web console; packages contains domain/application/engine/SDK contracts; extensions contains approved category artifacts; schemas/examples contain draft contracts and synthetic fixtures. infrastructure/deployments hold packaging design; tests holds intended test layers; scripts/tooling holds foundation tools; docs is the authoritative engineering specification.

The requested monorepo is created directly at the existing repository root, not in a second nested repository. Empty implementation directories use responsibility READMEs. Existing resources/images remain untouched and ignored pending publication review. See [root README](../../README.md).

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).

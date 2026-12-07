# Control Plane

Status: draft engineering specification; no production implementation exists.

## Owned responsibilities

Organizations/workspaces, identity/authorization, policy, connections/catalog, semantic models/metrics, pipelines/tools/MCP endpoints, BI publications, assistants, monitor/schedule definitions, extensions, resource versioning/configuration and deployment management are control-plane concerns.

## Execution handoff

Resolve a pinned definition closure, authenticate the caller and create an execution request. Never treat a control-plane permit as permanent authority: data plane re-evaluates current authorization/obligations and output access. Secrets are referenced, not embedded in jobs. Signed/audience-bound capabilities and mTLS/channel details remain a validation gate.

## Background work

Discovery/import/index/cleanup jobs run under separate worker identities. They invoke owning application ports and retain caller/scope provenance. Scheduling owns definitions here but dispatch runs in its own P1 process.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).

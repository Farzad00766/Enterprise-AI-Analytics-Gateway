# Container Architecture

Status: draft engineering specification; no production implementation exists.

## Runtime ownership

Web console is an untrusted browser client. Control-plane API and MCP gateway are protocol/composition hosts, not business-domain owners. Query runtime, analytics workers, extension runtime and background job workers have separate process identities and quotas. Background worker entry points may live in the control-plane app directory without sharing an API process. Scheduler is a future separate P1 process.

## State and infrastructure

Dedicated PostgreSQL stores operational metadata, context-owned schemas/tables and revision state. RabbitMQ/Celery, Valkey and S3-compatible artifacts are provisional adapter selections; they must preserve scope and not become domain APIs. Read-only source sessions are issued through brokered capabilities. No Compose service is created before validation.

See [container diagram](../14-diagrams/container-diagram.md).

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).

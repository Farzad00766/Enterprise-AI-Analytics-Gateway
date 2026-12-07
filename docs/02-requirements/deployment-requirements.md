# Deployment Requirements

Status: draft engineering specification; no production implementation exists.

- **DEP-001:** Deploy independently on-premise with dedicated PostgreSQL and one data plane; demonstrate installation without Oracle AI or LLM connectivity.
- **DEP-002:** Separate risky execution and background/scheduler processes from management request handlers; inspect runtime identities and quotas.
- **DEP-003:** Package target air-gap deployments using verified offline dependencies/artifacts and no mandatory external runtime calls; certification requires installation rehearsal.
- **DEP-004:** Protect metadata, logs, control channels and results under locality policy as well as raw data.
- **DEP-005:** Validate backup/restore and upgrade rollback before release using approved RPO/RTO and key recovery procedures.

Cloud/SaaS/hybrid and distributed planes are target architecture, not extra P0 topology commitments. See [deployment strategy](../10-infrastructure/deployment-strategy.md).

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).

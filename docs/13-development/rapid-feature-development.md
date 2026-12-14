# Rapid Feature Development and validation

[RD-P08](product-roadmap-decisions.md#rd-p08--approved--option-b) makes one coherent Feature Package the default delivery unit. Authorize a bounded objective, deliverables, requirements, dependencies, security boundaries, acceptance and execution permissions. Use the latest explicitly accepted baseline and preserve original IDs when work is split or merged. Prefer backend/API/frontend integration where it demonstrably advances the capability.

| Level | Use | Evidence |
|---|---|---|
| Development Validation | Ordinary implementation and docs work | Run targeted checks against touched behavior or documents, add relevant negative paths, and record actual commands, failures and omitted checks. |
| Milestone Validation | Integrated journey and cross-context baseline | Run milestone acceptance, full relevant regression at milestone boundaries and contract/isolation checks under the authorized validation profile. |
| Protected Change Validation | Security, migrations, protected data/effects, fixtures, historical evidence, production boundaries | Apply existing protected-change approvals, gate requirements, preservation proofs, staged acceptance and detailed archives/hashes where mandated. Scope and consent remain explicit. |

Resolve ordinary build, lint and test problems within the approved package. Use one consolidated report by default, preserving mandatory reviews and evidence. Stop for material architecture conflicts or unexpected protected effects and follow existing stricter rules. Authorization to implement a package grants no implied authority for dependency installation, migration, real data or secrets, publication, Git commit or push, production activation or gate closure. Record who must decide unresolved architecture and validation questions. Owner acceptance is a separate decision.

[Agent instructions](../../AGENTS.md) · [Definition of ready](definition-of-ready.md) · [Readiness gates](readiness-gates.md)

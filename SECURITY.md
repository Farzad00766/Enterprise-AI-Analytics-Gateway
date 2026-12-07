# Security policy

Status: design phase; there is no supported production release or established vulnerability response SLA. Do not deploy the scaffolding as a secure working platform.

Do not post credentials, raw enterprise data or exploitable details in public issues. Use an organization-approved private channel to repository administrators. A dedicated reporting address and disclosure process must be approved before release; absence of a private contact is a release blocker, not permission to publish sensitive reports.

All future reports should include affected version, isolated reproduction, tenant scope, impact and sanitized evidence. See [threat model](docs/08-security/threat-model.md) and [security testing](docs/08-security/security-testing.md). Secret references are not secrets; providers must authorize and resolve them at execution time.

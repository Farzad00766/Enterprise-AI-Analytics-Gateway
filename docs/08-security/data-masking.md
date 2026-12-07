# Data Masking

Status: draft engineering specification; no production implementation exists.

## Disclosure reduction

Apply configured masking/redaction/tokenization to protected columns before untrusted output or LLM/BI exposure. Distinguish display masking from authorization: aggregates, joins and filters can infer data and need policy as well. Version masks and ensure cached artifacts cannot cross policy fingerprints. Never claim anonymization without re-identification analysis.

## Enforcement owner

The owning context implements the policy enforcement point; central Governance owns decision semantics and operators own deployed isolation. Protocol/UI checks supplement but never replace execution and output controls.

## Required verification

Compare table, chart, export, MCP, assistant and paginated outputs for identical mask obligations; forbidden originals cannot appear in errors or artifacts.

## Review gate

Use [security requirements](../02-requirements/security-requirements.md) and record unproven adapter behavior in the [validation register](../13-development/open-issues-and-validation.md). No control is reported as implemented by this document.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).

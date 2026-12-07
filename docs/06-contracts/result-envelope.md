# Result Envelope

Status: draft engineering specification; no production implementation exists.

## Common analytical output

The [schema](../../schemas/results/result-envelope.schema.json) carries resultId, executionId, status, structured rows, output schema, optional authorized provenance, data timestamps, duration, quality/completeness/freshness, optional uncertainty, warnings, artifacts and pagination. Provenance can identify sources, semantic/metric/pipeline revisions and algorithm versions only when disclosure is allowed.

Validate each row against outputSchema fields and planned types after masking. Cross-field invariants require application checks: partial/stale/unknown results require visible warnings; strict policy cannot deliver incomplete required data; hasMore must agree with nextCursor; uncertainty bounds must be ordered. Previous-result fallback retains original data/execution timestamps and explicit staleness, never a false current timestamp. Artifact references are opaque, not public object URLs.

## Result-state refinements

Succeeded means execution completed under its quality policy, not that every source is necessarily current; visible quality/warnings must qualify it. Partial requires warnings and best-effort or explicitly authorized policy. Failed/cancelled envelopes contain no protected partial rows by default. An optional fallback object records originalResultId, reason and authorization timestamp, with authorized-previous quality policy, stale label and warning. Recheck access to the prior result and every page/artifact, preserving original data timestamps; fallback cannot disguise a failed current computation as fresh success.

Rows may be empty when an authorized artifact is the delivery vehicle; application validation requires data/artifact consistency and output schema. Byte/row limits, mask/derived inference, classification and lineage disclosure apply to both. Internal SQL, driver plan details, source names and hidden revisions are omitted unless explicitly authorized; absence of provenance is not an excuse to suppress freshness/completeness warnings.

Failed envelopes require the standard sanitized error object. Cancelled results have no protected rows and retain explicit status/warnings. Output fields can include a product LogicalType in addition to the legacy transport `type`: for example an exact decimal may use transport string plus logical decimal precision/scale/currency. Never encode a high-precision decimal as an approximate JSON number without an approved lossless mapping. Row/type matching, uncertainty bounds and temporal format semantics remain application validation responsibilities.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).

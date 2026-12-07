# Execution Plan

Status: draft engineering specification; no production implementation exists.

## Product-owned plan

Logical operators include source scan, projection, predicate, join, aggregation, sort, calculation and bounded output. Every operator carries typed input/output, source/revision references, mandatory policy obligations and classification. Physical plan nodes add engine/capability choice, authorized location, resource budget and transfer/materialization decisions.

An engine adapter must accept only supported operators, preserve obligations and return typed output or UNSUPPORTED_CAPABILITY. Routing considers location, permissions, freshness, complexity, cost, resources, sovereignty and source policy. Explain plans are separately filtered metadata. A machine schema for physical plans awaits engine PoCs; no engine object is a public contract.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).

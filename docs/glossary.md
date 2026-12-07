# Glossary

## Platform instance

An independently deployed and operated installation, initially dedicated to one enterprise customer.

## Organization

Logical enterprise authorization/ownership boundary within a platform instance; may own shared resources.

## Workspace

Organization-contained membership and private analytical resource scope.

## Tenant scope

Verified organization and optional workspace identity applied across storage, execution and disclosure.

## Control plane

Management of definitions, identity, policies, ownership, publications and deployment state.

## Data plane

Authorized source access, computation, artifacts, output enforcement and runtime resource management.

## Bounded context

Model, language and ownership boundary; not automatically a separate microservice.

## Definition

Editable resource authoring identity; does not itself pin executable state.

## Revision

Immutable definition snapshot for reproducibility where appropriate to the resource.

## Publication

Authorized binding of a chosen revision to an allowed consumer scope.

## Execution

Invocation with caller, inputs, pinned revisions, policy and observed outcome.

## Semantic model

Product-owned physical, logical and business definitions independent of execution engine.

## Metric

Typed business calculation with semantic scope, grain, dimensions and aggregation semantics.

## Logical Analytical Representation

Product-owned typed operators between semantic DSL and engine-specific plan.

## Analytical pipeline

Typed declarative analytical DAG, not a general-purpose operational workflow.

## Analytical tool

Governed callable definition referencing an authorized analytical revision with typed I/O.

## MCP endpoint

Logical protocol route with scoped tool catalogue and consumer policies; not a physical server per route.

## Policy obligation

Mandatory constraint such as row predicate, mask, quota or locality that an enforcement point must honor or deny.

## AI exposure

Separately authorized disclosure of metadata/samples/results to an LLM; not implied by reading.

## Materialization

Explicitly permitted persistent analytical copy of source/derived data in managed storage.

## Result envelope

Common structured data, schema, execution, quality and authorized provenance contract.

## Oracle AI

External enterprise automation/orchestration consumer, not a mandatory product dependency or Oracle Database.

## ResourcePack

Portable package kind for versioned definitions/dependencies; not a bundle of raw data or credentials.

## P0 / P1 / P2

Mandatory Balanced MVP / MVP enhancements / post-MVP target boundaries.

See [contract conventions](06-contracts/contract-conventions.md) for wire naming and version axes.

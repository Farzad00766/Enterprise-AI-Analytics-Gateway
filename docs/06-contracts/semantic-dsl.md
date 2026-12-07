# Semantic DSL

Status: draft engineering specification; no production implementation exists.

## Three-level model

The [draft schema](../../schemas/semantic/semantic-model.schema.json) separates physical connection/table/typed-column mapping, logical entities/attributes/grain/relationships and business concepts. Dependencies are explicit pinned references. Logical names must resolve to permitted physical mappings; validate unique names, column existence and relationship cardinality.

Resolve shared organization revisions and workspace extensions without mutating upstream definitions. Ambiguous join paths and grain multiplication require explicit model changes. Never serialize DuckDB/Polars/Ibis expressions as canonical DSL. [Example](../../examples/semantic-models/model-sales.json) uses only a single-source synthetic regional aggregate; time semantics and advanced calculations require future versioned extensions.

## Product-owned logical type system

[LogicalType](../../schemas/semantic/logical-type.schema.json) identifies boolean, integer, decimal, float, string, date, time, timestamp, duration, uuid, binary and json plus explicit nullability and applicable precision/scale/timezone/unit/currency. Decimal precision/scale must satisfy scale ≤ precision; timestamps require an explicit IANA zone or UTC. Integer width/range mapping, decimal precision above an engine's capability and binary/JSON operators require adapter validation before use. `number`/`datetime` in the original simple physical-column fixtures are legacy draft physical hints, not permission for implicit float/timezone conversion.

| Logical operation | Compatibility/invariant |
|---|---|
| Equality/join keys | Same logical type or explicitly lossless reviewed conversion; no string-to-number or timezone guessing |
| Ordered comparison | Comparable integer/decimal/float or compatible temporal type with explicit semantics; JSON/binary ordering not P0 |
| Sum/avg | Numeric operands; exact decimal accumulator/range and result type declared before routing |
| Count/distinct count | Count returns non-null integer; null inclusion and key normalization declared |
| Add/subtract | Compatible units/currencies; currency conversion requires separately authorized explicit rate/revision |
| Division | Explicit safe-zero/null policy and declared precision/scale; no silent float fallback |
| Timestamp operations | Normalize explicit instant/zone; business calendar/timezone remains part of semantic configuration |
| Null | Nullability propagates; no absent/NULL-to-zero coercion unless explicit coalesce |

## Proposed adapter mapping matrix (unvalidated)

| Logical | PostgreSQL | SQL Server | Oracle Database | DuckDB / Arrow |
|---|---|---|---|---|
| boolean | boolean | bit | version-specific SQL boolean or reviewed numeric mapping | BOOLEAN / bool |
| integer | smallint/integer/bigint with checked range | tinyint/smallint/int/bigint with signedness review | integral NUMBER(p,0) with range check | signed/unsigned widths / checked Arrow integer |
| decimal | numeric(p,s) | decimal(p,s)/numeric | NUMBER(p,s), handle unspecified/negative scale explicitly | DECIMAL capability / decimal128 or decimal256 if supported |
| float | real/double precision | real/float precision-dependent | binary_float/binary_double or explicitly approximate NUMBER mapping | FLOAT/DOUBLE / float32/64 |
| string | text/varchar | nvarchar/varchar with encoding/collation review | VARCHAR2/NVARCHAR2/CLOB with driver limits | VARCHAR / utf8 or large_utf8 |
| date/time/timestamp | date/time/timestamp/timestamptz | date/time/datetime2/datetimeoffset | DATE includes time; TIMESTAMP and timezone variants need distinct mapping | temporal units/timezones explicitly matched |
| duration/uuid/binary/json | interval/uuid/bytea/jsonb | explicit supported duration/uniqueidentifier/varbinary/JSON representation | INTERVAL/RAW/BLOB/JSON version-specific | engine/Arrow interval, UUID representation, binary/JSON adapter mapping |

Every cell is a proposal, not compatibility evidence. Validate exact server/driver versions, decimal overflow, temporal precision/DST, collation, JSON/binary and Arrow round trips under VAL-004/005; unsupported or lossy conversions reject. Arrow is an interchange adapter, not the domain type system.

## Entity grain, keys and relationships

Grain is the declared uniqueness level of one logical row, e.g. customerId, accountId, transactionId or `(accountId,businessDate)`. primaryIdentifiers and candidateKeys identify/propose uniqueness, but sampling cannot prove uniqueness of all source data. Null keys and duplicate observations trigger validation/quality behavior. Attributes may have typed physicalColumn mappings or validated calculated ASTs; mutually incompatible/missing mapping variants reject in semantic validation. Time dimensions explicitly bind business date/time, timezone and calendar.

Relationships declare one-to-one, one-to-many, many-to-one or many-to-many with join keys, approved joinType/direction and optional bridgeEntity/crossSource marker. Join graphs may have cycles, but the selected query path must be unambiguous and bounded; model imports/metric dependency graphs must be acyclic. Many-to-many requires an explicit bridge, allocation/distinct semantics and reviewed grain-preserving plan; it is not automatically executable in P0. `crossSource=true` is a declaration, not movement permission or compatibility.

Fan-out/chasm traps occur when unrelated child sets multiply a parent measure. Preserve each measure's base grain, preaggregate children independently before join, or reject if correct aggregation cannot be demonstrated. DISTINCT on measure values is not a general correction. Multiple valid paths require an explicit authorized named path; never pick a convenient join silently. Restricted attributes cannot be recovered through keys, predicates or derived metrics.

## Federated composition and impact

Imports name an alias, pinned modelRef and reference/extend mode. Resolve dependency DAG, reject cycles, inaccessible revisions and alias/name collisions unless a qualified explicit rename rule exists. A workspace extension can add authorized local definitions but cannot override inherited source/row/column/classification restrictions or mutate shared ownership. Cross-model authorization intersects every dependency.

Shared edits create new immutable revisions; dependents remain pinned rather than auto-upgraded. New publication validates the entire closure; revoked/incompatible/deleted dependencies invalidate availability at planning/execution even if an old tool descriptor is cached. Impact analysis follows model → metric → query/pipeline → tool/result references and redacts inaccessible lineage. Rebinding requires explicit validation/publication; no automatic copy of shared data.

## Banking acceptance fixture

[Synthetic dataset](../../examples/sample-data/banking.json): customer c1 owns accounts a1/a2; a1 has transactions t1/t2, a2 has t3. Account deposits 100+200 total 300. Joining accounts directly to transactions and summing deposits yields **400**, an incorrect fan-out. Aggregate deposits at account/branch grain independently of transaction child counts, then join branch aggregates to retain 300. A branch dimension reached through both account.branch and customer.homeBranch is ambiguous unless the requested path/business meaning is explicit. Account daily snapshots have `(accountId,businessDate)` grain; balances are not additive over dates.

The [three-level banking model fixture](../../examples/semantic-models/banking.json) declares customer/account/transaction/daily-snapshot keys, attribute types and relationships. Physical SQL identifiers use snake_case, logical identifiers use hyphenated names and the explanatory JSON rows use camelCase. A future synthetic database fixture loader must explicitly map these documented names (e.g. customerId → customer_id → customer-id); no engine/connector is claimed to perform automatic conversion. The daily snapshot rows are branch-aggregate observations for the averaging oracle, not falsely asserted complete account-level source rows.

- **FR-GRAIN-001:** Reject ambiguous or fan-out-unsafe aggregation paths and loss-prone type mappings before source execution.
- **AC-GRAIN-001:** Banking fixture yields branch deposits 300 through a grain-safe plan; unsafe joined sum and ambiguous branch path are rejected or explicitly resolved, never silently accepted.

These are Phase 3/4 semantic/execution tests, not Phase 1 implementation blockers or executed arithmetic-engine tests.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).

# Metric DSL

Status: draft engineering specification; no production implementation exists.

## Metric definition

The [draft schema](../../schemas/semantic/metric.schema.json) supports the original simple aggregation shape and a mutually exclusive typed expression shape. The latter requires category, grain, outputType and explicit pinned dependencies. These are authoring variants, not different database tables or engines. Existing simple fixtures remain valid; draft additions do not claim a runtime migration has occurred.

Certification is optional metadata under policy, not mandatory for all metrics. A published metric does not grant source or export rights. See [example](../../examples/metrics/revenue.json) and [metrics specification](../05-subsystems/metrics-engine.md).

## Typed expression AST

[Expression schema](../../schemas/semantic/metric-expression.schema.json) permits literal, attribute_ref, measure_ref, metric_ref, binary_op, unary_op, conditional, aggregation and approved function_call variants. No free expression/SQL/code string is evaluated. A future textual formula editor must compile to the same validated tree; never use Python eval/exec or expose arbitrary SQL functions.

| Node | Signature / inferred result |
|---|---|
| literal | Declared LogicalType plus matching scalar; exact decimals use canonical decimal text |
| attribute_ref / measure_ref | Resolve entity/attribute in authorized pinned semantic scope; measure_ref needs approved measure semantics |
| metric_ref | Resolve explicit resourceId/revision; use dependency output grain/type and propagate all source permissions |
| binary_op | add/subtract/multiply on compatible numeric units; comparisons produce nullable boolean; and/or require boolean |
| unary_op | negate numeric; not boolean; is_null returns non-null boolean |
| conditional | Boolean condition and compatible branch types/units; result nullability is union of reachable branches |
| aggregation | sum/count/count_distinct/avg/min/max over valid typed operand and optional boolean filter at base grain |
| safe_divide | Two numeric operands plus explicit onZero null/zero/error; declared decimal precision/scale |
| coalesce | Two to sixteen compatible typed operands; explicit alternative, not implicit missing-to-zero conversion |

Validate literal/type matching, reference existence, aggregation nesting, operand/result inference, unit/currency compatibility and inferred versus declared output type. Unknown nodes/functions reject. Proposed authoring bounds: depth 32, 512 total AST nodes, 64 dependency references; enforce stricter server policy where configured and validate bounds before compiling. Structural schemas do not prove these semantic constraints. Integer overflow/decimal overflow produce explicit validation/execution error or approved wider exact type, never silent wrap/float conversion. Decimal rounding mode/scale must be recorded with the compiled plan; cross-engine equality requires PoC. Null propagates except declared count/is_null/coalesce/conditional semantics. Empty sum/avg behavior and division by zero are explicit, not engine defaults.

## Categories, dependencies and authorization

Simple, calculated, ratio, conditional, time-based, semi-additive and derived categories describe business semantics. Resolve metric-reference DAG by pinned revision, detect cycles, topologically infer type/grain and reject incompatible base/aggregation levels. A ratio's numerator/denominator must share compatible output grain and dimensions. Publishing a derived metric never grants rights to its attributes or dependencies. Consumers see only allowed metadata and governed results, not hidden formula lineage. Shared revision changes do not silently rebind dependencies; revocation blocks future execution even when an older definition remains retained for audit.

## Time behavior and priority

P0 design subset: explicit time dimension, business timezone/calendar, caller-selected complete period filters and grain-preserving sum/count/distinct/ratio arithmetic. Time-aware semi-additive definitions can be stored but execution remains disabled until capability validated. Period-to-date, previous-period/growth, rolling windows, fiscal calendar transforms, snapshot selection and specialized semi-additive calculations are proposed/post-P0 capabilities (basic statistics/forecasting stays P1).

TimeBehavior explicitly identifies mode/dimension/timezone/calendar, missingPeriod null/error and incompletePeriod warn/error. No host timezone default, carry-forward or missing-day zero is implicit. Snapshot averaging must specify one approved observation per business day, denominator/weighting, missing days and freshness. A daily balance sums across accounts at a date but not across dates; calendar/fiscal alignment and DST conversion require semantic/engine tests before enabling. Never claim these target examples are mandatory P0 time engine support.

## Synthetic business examples

Definitions: [total deposits](../../examples/metrics/total-deposits.json), [unique customers](../../examples/metrics/unique-customers.json), [profit](../../examples/metrics/profit.json), [profit margin](../../examples/metrics/profit-margin.json), [NPL ratio](../../examples/metrics/npl-ratio.json), [growth](../../examples/metrics/growth-rate.json), [average balance](../../examples/metrics/average-balance.json), [conditional volume](../../examples/metrics/conditional-volume.json). Input/expected values are in the [banking fixture](../../examples/sample-data/banking.json); logical hyphenated field names map explicitly to its camelCase source fields in a model mapping, not by implicit name conversion.

| Metric | Dependencies / grain | Expected type / arithmetic assertion | Edge cases and disclosure |
|---|---|---|---|
| Total Deposits | account.deposit, branch grain | Decimal USD; 100+200 = 300 | Duplicate transaction joins must not multiply balance; source read required |
| Unique Customers | account.customer-id, branch grain | Integer; distinct c1 = 1 | Null identifier policy explicit; identity classification persists |
| Profit | account.revenue minus operating-cost after aggregation | Decimal USD; 50−15 = 35 | Mixed currencies reject; both protected attributes authorized |
| Profit Margin | profit revision / aggregated revenue | Decimal ratio; 35/50 = 0.700000 | Revenue zero → null with warning; no unauthorized profit dependency |
| Non-Performing Loan Ratio | non-performing-balance / loan-balance | Decimal ratio; 10/400 = 0.025000 | Zero/null denominator follows explicit safe_divide; no declassification by aggregation |
| Growth Rate | current-period 300, previous-period 240 pinned metric bindings | Decimal ratio; (300−240)/240 = 0.250000 | Missing prior period → null/error; calendar alignment required; target capability not P0 execution |
| Average Balance | daily-snapshot.balance; branch after daily account aggregation | Decimal USD; unweighted complete two-day (100+200)/2 = 150 | Fixture has two complete observations; missing/duplicate days are not silently averaged; time capability gated |
| Conditional Transaction Volume | transaction.amount filtered approved=true | Decimal USD; 10+30 = 40 | Condition must be boolean and authorized; denied flag cannot be inferred through result |

`current-deposits` and `previous-deposits` in the growth definition are explicit required external fixture bindings, not falsely claimed exported resources. Their authorized time-window definitions and snapshot/calendar validation are required before execution. Expected numbers are hand-defined test oracles, not executed metrics-engine results.

## Semantic negative suite (future engine tests)

Circular metric refs; missing attribute; string sum; currency-mismatched arithmetic; unsafe function; nested/incompatible aggregation; wrong or empty grain; unsupported time function; inaccessible model/metric/source; conflicting revision and stale calendar. Malformed function/aggregation/grain fixtures already exercise structural rejection. Schema-valid cycle, invalid reference/type/grain/time and unauthorized references require semantic/integration validation at Gate C; do not report those runtime tests as passed.

- **FR-METRICAST-001:** Compile only validated typed expressions with acyclic pinned dependencies, preserved grain and transitive authorization.
- **AC-METRICAST-001:** The eight documented oracles and semantic negative cases are tested when capabilities are implemented; unsupported time/engine operations fail explicitly without hidden execution fallback.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).

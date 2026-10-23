# RouteResult contract v2

Status: Week 7 public contract for participants №2 and №3.

This revision extends, but does not reinterpret, the Week 5–6
[`route-result-v1.md`](route-result-v1.md) contract. The v1 result fields,
statuses, risk metrics, signed-ID rules, and geometry ownership remain valid.
Week 7 adds a risk-aware optimization objective and the native boundary needed
to compare the shortest and safest route under one risk snapshot.

## Route objectives

For an edge `e`, define its active risk as:

```text
active_risk(e) = overlay[e.id] if present, otherwise e.base_risk
```

The risk-aware edge cost is:

```text
edge_cost(e) = e.distance_m * (1 + risk_lambda * active_risk(e))
```

The two comparison variants use the same immutable graph and the same
request-scoped `RiskField`:

| Variant | Optimization objective | Risk metrics |
|---|---|---|
| shortest | `sum(e.distance_m)` | calculated from the active risk on the selected edges |
| safest | `sum(edge_cost(e))` | calculated from the same active risk used by the objective |

`RouteResult.distance_m` is always the sum of physical `edge.distance_m` on
the selected route. It never contains the risk-adjusted objective. The
risk-adjusted sum is an internal search cost and is not exposed as
`distance_m`.

The v1 metrics keep their definitions:

```text
weighted_risk = sum(e.distance_m * active_risk(e)) / sum(e.distance_m)
max_edge_risk = max(active_risk(e))
```

An empty overlay is valid and makes every edge fall back to `base_risk`. A
partial overlay replaces only the listed edges. Building or using an overlay
must not mutate the graph, so one request cannot change a later request.

## Native C++ boundary

The Week 7 entry points are:

```cpp
RouteResult risk_aware_path(
    const Graph& graph,
    NodeId source,
    NodeId target,
    double risk_lambda
);

RouteResult risk_aware_path(
    const Graph& graph,
    NodeId source,
    NodeId target,
    const RiskField& risk_field,
    double risk_lambda
);
```

The overload without a `RiskField` is equivalent to using an empty overlay.
Distance-only Dijkstra remains the shortest-route algorithm; supplying a
`RiskField` to it affects reported risk metrics, not its optimization
objective.

## Exact pybind API

One loaded `RouterGraph` exposes the comparison boundary:

```python
RouterGraph.shortest_path_with_risk(
    source,
    target,
    edge_ids,
    probabilities,
)

RouterGraph.risk_aware_path(
    source,
    target,
    edge_ids,
    probabilities,
    risk_lambda,
)
```

`source` and `target` are signed-int64 IDs represented by Python integers.
`edge_ids` and `probabilities` are one-dimensional, equal-length sequences;
ordinary Python lists are accepted, and NumPy arrays must be one-dimensional.
The binding validates values before normalizing them to signed-int64 and
float32, respectively. Edge IDs use the complete signed-int64 range,
including zero and negative values. Every overlay edge ID must exist in the
loaded graph and occur at most once. Every probability must be finite and
inside `[0, 1]`.

Probability elements and `risk_lambda` accept Python `int`/`float` scalars and
NumPy integer/floating scalars (excluding `timedelta64`). Python and NumPy
booleans, complex values, strings, datetime/timedelta values, masked values,
nested array objects (including zero-dimensional arrays), and objects supported only
through custom `__float__`/`__index__` conversions are not real scalar inputs
and raise `ValueError`. A one-dimensional object array is valid only when each
element is an accepted scalar; storing an array in it does not unwrap that
element. Numeric bounds are checked before narrowing the input precision.

Both methods return the v1 dictionary shape:

```text
status, nodes, edges, distance_m, weighted_risk, max_edge_risk, expanded_nodes
```

Python integers preserve signed-int64 node and edge IDs. At the REST boundary,
edge IDs remain canonical base-10 strings as required by v0; JavaScript JSON
numbers must not be used for these IDs.

Invalid NumPy dimensions, unequal sequence lengths, unknown or duplicate edge
IDs, and invalid probabilities are rejected with `ValueError`. Inputs must not
be truncated, renumbered, silently ignored, or clamped.

## Lambda and numeric validation

`risk_lambda` must be finite and greater than or equal to zero. A negative,
NaN, or infinite value is rejected with `ValueError` at the Python boundary
(`std::invalid_argument` in the C++ API). Every derived edge and accumulated
objective cost must also remain finite; numeric overflow is an error rather
than a reason to return a partial route.

For the same graph, endpoints, and overlay, `risk_lambda == 0` preserves the
shortest route and its physical/risk result values. `expanded_nodes` is a
search diagnostic and is not part of that semantic equality.

## Zero and unavailable routes

The v0/v1 status meanings remain unchanged:

| Case | `status` | `nodes` | `edges` | distance and risk metrics |
|---|---|---|---|---|
| `source == target` | `ok` | `[source]` | empty | all `0.0` |
| missing source | `invalid_source` | empty | empty | `None` |
| missing target | `invalid_target` | empty | empty | `None` |
| no directed path | `unreachable` | empty | empty | `None` |

The REST variant for a zero-length route has `geometry: null`; neither Python
nor the frontend may invent a point or a two-coordinate zero-length
`LineString`.

The REST comparison may use `status: "unavailable"` only when a route variant
could not be produced by the owning service. Such a variant has a non-empty
`reason`, empty `edge_ids`, and `null` geometry, distance, and risk metrics. It
must not contain a fabricated native result. Native invalid endpoints and an
unreachable graph retain their explicit C++ statuses and are mapped by the
Python API layer; `unavailable` is not a fifth `RouteStatus`.

## Determinism

For one immutable graph snapshot, overlay, endpoint pair, and lambda, the
selected route is deterministic. The v0 rules continue to apply to the active
objective: outgoing edges are visited in ascending `EdgeId` order, queue ties
are resolved deterministically by node ID, and an equal-cost candidate does
not replace the predecessor already selected. A different graph version,
overlay, or lambda is a different routing input and may legitimately select a
different path.

## Python ownership and integration boundary

Python endpoints are parsed before conversion to native `NodeId`. They must be
exact integers in the signed int64 range; Python `bool`, floats and strings are
rejected with `ValueError`. Integer objects implementing `__index__`, including
NumPy integer scalars, are supported without floating-point conversion. The
same parser validates overlay edge IDs and the legacy shortest/A* entry points.
Booleans and NumPy array objects are not scalar IDs, even if a particular
NumPy version provides an `__index__` conversion for them.

The route search and both optimization objectives are native C++ behavior.
Python owns orchestration, model invocation, endpoint resolution, ordered
geometry lookup, REST serialization, and error mapping. It must call the
native methods above and must not implement a second routing algorithm or a
Python routing fallback.

Participant №3 owns producing model probabilities and mapping them to stable
graph `EdgeId` values. Participant №2 owns validating and consuming that
request overlay in the native router and exposing the shortest/safest
comparison. For one comparison response, both native calls receive the exact
same edge-ID/probability arrays; missing model entries use the same graph
`base_risk` fallback in both calls.

The per-edge `base_risk` fallback is part of normal overlay semantics, not a
Python routing fallback. A claim that "real ML risk changes the C++ route" is
valid only when the probabilities came from participant №3's real inference
service and the changed native result is compared against an explicit
baseline. Fixtures, mocks, or hand-written probabilities test the boundary but
do not by themselves satisfy that cross-participant end-to-end claim.

## Acceptance invariants

- `risk_lambda_zero`: with identical graph, endpoints, and overlay, the
  risk-aware result has the same status, ordered nodes/edges, physical
  distance, and risk metrics as the shortest result.
- `high_risk_edge_avoided`: when the risk penalty makes an alternative's total
  objective lower, the safest result selects that alternative while reporting
  its physical distance rather than its objective cost.
- Reusing the graph after either call yields results based only on the overlay
  passed to that call.
- The frontend comparison labels and renders the two returned native variants;
  it does not recompute route choice or route metrics.

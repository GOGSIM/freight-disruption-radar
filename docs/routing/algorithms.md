# Routing algorithms and result contracts

## One kernel, three objectives

[dijkstra.cpp](../../cpp-router/src/dijkstra.cpp) implements one `shortest_path`
kernel selected by `SearchAlgorithm`. Public overloads in
[routing.hpp](../../cpp-router/include/freight_router/routing.hpp) select one
target or a set, a `RiskField` and optionally a `ScenarioOverlay`.

For a permitted directed edge e, physical distance d is finite and strictly
positive; effective risk r is in [0,1]. The objectives are:

| Strategy | Relaxation cost | Priority |
|---|---|---|
| Dijkstra shortest | d | g |
| A* shortest | d | g + h |
| Risk-aware | d × (1 + lambda × r) | g |

Lambda must be finite and nonnegative. There is no separate risk-aware A*
implementation. `distance_m` is always physical length, including for a safest
route; it is not the risk objective. Lambda zero remains an explicit value.

Effective risk precedence is: exclude a blocked edge; otherwise manual value
(including 0), then model override, then graph base risk. Empty UI input means
inherit. Missing model coverage is not evidence of risk zero. The service
requires supported graph/context identity before using predictions.

## Search and reconstruction

```text
validate scenario association
reject unknown source; reject empty or partly unknown target set
if source belongs to targets: return ok with [source], [], zero metrics
g[source] = 0; push (h(source), 0, source)
while frontier is not empty:
    pop smallest (estimated_total, objective_cost, node)
    discard if objective_cost differs from current g[node]
    increment expanded_nodes
    if node is a target: reconstruct and return
    for each outgoing edge in EdgeId order:
        skip blocked edges
        compute finite edge cost and candidate = g[node] + cost
        reject nonfinite cost or sum
        if candidate strictly improves the destination:
            save predecessor node, edge, distance and effective risk
            update g; push (candidate + h(destination), candidate, destination)
return unreachable
```

The priority queue is a min-heap over `(f, g, NodeId)` using tuple ordering.
Stale entries are discarded rather than decreased in place. Equal objective
costs do not overwrite a predecessor. Different equal-optimum edge lists between
strategies are allowed; tests compare legality and objective, not an arbitrary
universal tie route. Reconstruction walks predecessors backwards, then reverses
both node and edge arrays. Reverse-direction edges are independent records.

## A* lower bound

For target set T, `h(v) = scale × min(Haversine(v,t), t in T)`.
[Graph construction](../../cpp-router/src/graph.cpp) maintains
`scale = min(1, d(e)/Haversine(from,to))` over positive straight-line distances.
An edge lacking an endpoint coordinate sets graph scale to zero. Coincident
positions have straight-line distance zero and do not require division.

Every edge therefore costs at least the scaled geographic lower bound. The
spherical triangle inequality makes the minimum-to-target-set heuristic a lower
bound compatible with physical edge costs. Removing blocked edges cannot create
a cheaper route and does not invalidate it. If scale is zero, A* uses a zero
heuristic. A* does not promise fewer expansions or lower latency on every graph;
distance calculations and target-set size also cost time.

EU target sets contain all allowed arrival states of a physical destination.
This is one search, not separate routes to every state. A mixed known/unknown
target set is invalid; duplicates are harmless to membership. Turn restrictions
are compiled by the producer, not inferred by C++ from OSM relations.

## Metrics and numerical behaviour

For a nonempty path:

```text
distance_m   = sum(d_e)
weighted_risk = sum(d_e * r_e) / sum(d_e)
max_edge_risk = max(r_e)
```

The implementation divides each selected distance by the maximum selected
distance before accumulating the weighted mean. This avoids multiplying
subnormal distances by risk directly. The final weighted mean is capped by the
selected maximum to correct final floating-point roundoff. Native risk storage
is float32; sums/objectives use double. Nonfinite distances, probabilities,
lambda and overflowing objective/distance sums are rejected. This is not
arbitrary-precision arithmetic. The Python adapter rounds both REST aggregate
risk metrics to six decimals; UI validation retains its existing tolerance.

For the committed [dev-mini edges](../../data/sample/dev-mini/road_edges.csv),
without model overrides and with lambda=2:

| Path 1 → 6 | Edges | Distance | Weighted / max risk | Objective |
|---|---|---:|---:|---:|
| Physical shortest | 101,103,105 | 3000 m | 0.343333… / 0.81 | 5060 |
| Risk-aware optimum | 107,109,111 | 3600 m | 0.176666… / 0.20 | 4872 |

The shortest search minimizes 3000, while its risk objective evaluated at lambda
2 is 5060; its shortest diagnostics trace uses lambda 0 and reports cost 3000.
Blocking 103 leaves the 3600 m detour. Explicit manual risk 0 on 103 reduces
the first path's lambda-2 objective to 3440. These are fixture scores for an
algorithm example, not predicted incident probabilities or proof of road safety.

## Status, validation and complexity

Native statuses: `invalid_source`, `invalid_target`, `unreachable`, `ok`.
Failure has empty node/edge arrays and absent metrics. Same-node success has one
node, no edges, all three metrics zero and expanded_nodes=1. REST adds
`geometry: null`. A positive route requires edges and a line; unavailable risk
is a distinct REST variant, never a zero-score success.

The diagnostic/pybind boundary validates exact signed-int64 IDs, arrays,
probabilities and lambda before native early returns. The bare kernel validates
scenario association before source/target, and risk-aware overloads validate
lambda first. `RiskField` alone does not validate its IDs against a graph;
graph-aware binding/diagnostic construction does. Do not generalize boundary
validation order to every low-level overload.

With expected constant hash access and a consistent heuristic, the usual search
bound is O((V+E) log(V+E)), with up to O(E) queued entries and O(V) predecessor
state. A* additionally evaluates up to k target distances per heuristic call:
O(k) per evaluation, potentially O(kE) overall. Hash collisions, duplicate queue
entries and construction costs prevent an unconditional textbook worst-case
claim. Graph storage is O(V+E); request state is separate from shared graph.

Contracts: [route result](../../contracts/route-result-v2.md),
[risk overlay](../../contracts/risk-overlay-v1.md),
[graph loader](../../contracts/graph-loader-v0.md),
[scenario routing](../../contracts/scenario-routing-v1.md),
[diagnostics](../../contracts/route-risk-diagnostics-v1.md).
Verification includes Catch2 `astar_test`, `target_set_test`, `scenario_test`,
`risk_aware_test`, `stability_test`, `risk_diagnostics_test` and the independent
[W14 Floyd–Warshall oracle](../../cpp-router/tests/week14_oracle_test.cpp).

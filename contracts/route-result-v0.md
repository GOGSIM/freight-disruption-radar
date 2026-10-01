# RouteResult contract v0

Status: Week 3 public contract for participants №2 and №3.

## Scope

This contract covers shortest-path results returned by the C++ core. Graph
loading is defined separately in `graph-loader-v0.md`. Coordinate/zone endpoint
resolution and GeoJSON assembly belong to Python and are not C++ concerns.

## Public C++ API

```cpp
enum class RouteStatus {
    ok,
    invalid_source,
    invalid_target,
    unreachable,
};

struct RouteResult {
    RouteStatus status;
    std::vector<NodeId> nodes;
    std::vector<EdgeId> edges;
    std::optional<double> distance_m;

    bool found() const noexcept;
};

RouteResult dijkstra_shortest_path(
    const Graph& graph,
    NodeId source,
    NodeId target
);
```

`found()` is true exactly when `status == RouteStatus::ok`.

## Result invariants

| Status | `nodes` | `edges` | `distance_m` |
|---|---|---|---|
| `ok`, source != target | ordered, includes both endpoints | ordered traversal IDs | finite and positive |
| `ok`, source == target | `[source]` | empty | `0.0` |
| `invalid_source` | empty | empty | `nullopt` |
| `invalid_target` | empty | empty | `nullopt` |
| `unreachable` | empty | empty | `nullopt` |

Endpoint validation checks source before target. If both IDs are absent, the
result is `invalid_source`.

## Directed graph semantics

An edge is traversable only from `Edge.from` to `Edge.to`. A reverse traversal
requires a separate edge with its own stable `EdgeId`. Returned IDs are never
renumbered and keep traversal order.

## Deterministic tie-break v0

1. The priority queue orders candidates by `(distance_m, NodeId)`.
2. Outgoing adjacency is stored in ascending `EdgeId` order.
3. An equal-cost candidate does not replace an already selected predecessor.

This rule is deterministic for one immutable graph snapshot. Changing node or
edge IDs creates a different graph version and may change the chosen equal-cost
path.

## Python/pybind11 mapping

| C++ | Python/API boundary |
|---|---|
| `RouteStatus::ok` | `"ok"` |
| `RouteStatus::invalid_source` | `"invalid_source"` |
| `RouteStatus::invalid_target` | `"invalid_target"` |
| `RouteStatus::unreachable` | `"unreachable"` |
| `nodes` | `list[int]` using int64-compatible values |
| `edges` | `edge_ids: list[int]` using int64-compatible values |
| `distance_m` | finite JSON number for `ok`, otherwise `null` |

Python obtains edge geometry by an order-preserving lookup of `edge_ids` and
adds `graph_version` to the REST response. The binding must not invent geometry
or silently turn invalid endpoints into `unreachable`.

The versioned happy-path boundary example is
`contracts/examples/route-result.json`. The frontend request example is
`contracts/examples/route-request.json`; the final REST comparison response
remains `contracts/examples/route-comparison.json`.

## Forward compatibility

Risk-aware cost, `weighted_risk`, `max_edge_risk`, A*, and scenario overlays are
not part of v0. They require an explicit later contract revision; v0 fields and
status meanings remain stable.

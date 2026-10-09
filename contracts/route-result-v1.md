# RouteResult contract v1

Status: Week 5–6 public contract for participants №2 and №3.

This revision extends, but does not reinterpret, the Week 3
[`route-result-v0.md`](route-result-v0.md) fields.
The current pybind happy-path example is
[`examples/route-result.json`](examples/route-result.json); the preserved v0
example is [`examples/route-result-v0.json`](examples/route-result-v0.json).

## C++ result

For `status == ok`, both Dijkstra and A* return:

```text
nodes             ordered NodeId sequence
edges             ordered EdgeId sequence
distance_m        sum(edge.distance_m)
weighted_risk     sum(distance_m * active_risk) / distance_m
max_edge_risk     max(active_risk)
expanded_nodes    settled search nodes, including the target
```

The zero-length route has distance and both risk metrics equal to `0.0`.
Invalid or unreachable routes have no distance or risk metrics. Their ordered
node/edge sequences are empty.

## Risk field

`RiskField` is an immutable, request-scoped `EdgeId -> probability` overlay.
An override replaces `Edge.base_risk`; an absent override falls back to the
edge value stored in the graph. Every probability must be finite and inside
`[0, 1]`.

Week 5 uses the field for route metrics only. The risk-aware cost formula is a
Week 7 change and is deliberately not applied to Dijkstra or A* in this
contract.

## A* heuristic

A* uses Haversine straight-line distance between graph nodes. The graph scales
that value by the smallest observed `edge.distance_m / endpoint_haversine_m`
ratio, capped at `1.0`. This keeps the heuristic admissible even for synthetic
or simplified snapshots whose stored distance is shorter than the geodesic
distance implied by their coordinates. If any traversable edge lacks
coordinates, the scale becomes zero and A* safely degrades to Dijkstra.

Correctness invariant:

```text
A*.distance_m == Dijkstra.distance_m
```

for the same immutable graph, endpoints, and distance cost.

## Python and REST boundary

The pybind result keeps signed int64 node/edge IDs as Python integers and also
exports the metrics above. REST continues to serialize `edge_ids` as canonical
base-10 strings so JavaScript never loses `BIGINT` precision. Route geometry is
still assembled by Python from the ordered result; C++ does not own GeoJSON.

# C++ routing architecture

W15, participant 2. Source and contracts are authoritative; this document does
not change the production routing strategy or the frozen REST API.

## Data flow and responsibility

```mermaid
flowchart LR
  CSV[Manifest and directed CSV snapshot] --> Reader[Python snapshot reader]
  Reader --> Arrays[Validated typed arrays]
  Arrays --> Native[Owned RouterGraph / Graph]
  Context[Server model probabilities] --> Field[Request RiskField]
  Edits[Published scenario edits] --> Overlay[Request ScenarioOverlay]
  Native --> Search[Const graph search]
  Field --> Search
  Overlay --> Search
  Search --> Result[RouteResult and ordered trace]
  Result --> Adapter[Python directed geometry and schemas]
  Adapter --> UI[Scenario Workspace]
```

The [snapshot reader](../../etl/providers/road_graph.py) validates the manifest,
network identity, CSV shapes and geometry. The
[binding](../../cpp-router/bindings/pybind_module.cpp) converts Python inputs,
checks canonical integer and finite numeric values and constructs its own C++
graph using [build_graph](../../cpp-router/src/graph_loader.cpp).
The search does not query PostGIS, train models, parse hazards or interpret
Eurostat/NOAA/FEMA. Producers supply directed graph and risk data.

The [Python adapter](../../backend/app/routing.py), including `RouterRegistry`,
loads native support lazily. A Python-only import is not evidence of native
readiness. Missing module, unsupported capabilities or invalid snapshot produce
explicit unavailability rather than a mock routing fallback. Physical HTTP
routing currently calls `shortest_path` / `shortest_path_to_any` (Dijkstra).
Available A* methods and faster benchmark results do not switch that default.

## Storage, ownership and lifetime

| Type | Owns / stores | Lifetime and invariant |
|---|---|---|
| [GraphSnapshot](../../cpp-router/include/freight_router/graph_snapshot.hpp) | `string_view` and spans over caller arrays | Non-owning construction input; not a retained NumPy view |
| [Graph](../../cpp-router/include/freight_router/graph.hpp) | Node map, EdgeId set, map of outgoing-edge vectors, optional metadata | Built through mutators; search receives `const Graph&` |
| `RouterGraph` | One `Graph` by value | Owns native graph after the constructor returns |
| [RiskField](../../cpp-router/include/freight_router/risk_field.hpp) | Probability map and blocked-ID set | Request-owned; no graph mutation |
| [ScenarioOverlay](../../cpp-router/include/freight_router/scenario_overlay.hpp) | Manual risks/blocked IDs, pointer to its graph | Graph must outlive overlay; `validate_for` checks graph association |
| [RouteResult](../../cpp-router/include/freight_router/routing.hpp) | Ordered node/edge vectors, optional metrics, expanded count | Returned value; does not own or mutate graph |

`Graph` is not an intrinsically immutable C++ type. Construction uses
`reserve`, `add_node` and `add_edge`; the service treats the completed snapshot
as fixed. Concurrent searches use request-local queues/maps/overlays and const
graph access. Rebuilding a graph in place while a search reads it is outside
this lifetime contract.

[graph.cpp](../../cpp-router/src/graph.cpp) uses hash maps/sets with outgoing
vectors ordered by EdgeId. This is not CSR or a flat adjacency array. Sorted
vector insertion can move existing elements; the build cost must not be
described as unconditionally linear. `reserve` reduces construction allocations
without changing representation.

[NodeId and EdgeId](../../cpp-router/include/freight_router/types.hpp) are signed
64-bit integers, including sparse IDs, zero and negatives. They are keys, not
array offsets. REST uses canonical decimal strings to avoid JavaScript precision
loss. `GraphMetadata` binds data pack, graph version and network release; geometry
and IDs from another version cannot be substituted merely because counts match.

## Paired scenario calculation

```mermaid
sequenceDiagram
  participant UI as Workspace
  participant API as route_diagnostics.py
  participant ML as Risk service
  participant CXX as RouterGraph
  participant DB as Scenario store
  UI->>API: request + nested risk_context + scenario_id
  API->>DB: validate published scenario and graph identity
  API->>ML: capture one prediction context (when supported)
  ML-->>API: model / batch / EdgeId probabilities
  API->>CXX: compare_diagnostics(model, manual, blocked, lambda)
  CXX-->>API: baseline and scenario × shortest and safest traces
  API->>DB: persist result and captured identities
  API-->>UI: comparisons, ordered diagnostics, result UUID
```

The [diagnostics adapter](../../backend/app/route_diagnostics.py) binds the same
graph/model/batch to the pair. C++
[compare_diagnostics](../../cpp-router/src/risk_diagnostics.cpp) validates model
IDs and probabilities, builds one overlay and executes four searches. Each
directed occurrence retains ordinal, endpoints, base/model/manual/effective risk
and objective cost. Shortest trace cost uses lambda zero; safest trace uses the
requested lambda. A partial prediction falls back to base for the missing edge,
not to zero. Blocking wins over either risk field.

The binding copies/validates Python values before releasing the GIL around
`scenario_overlay_path` and `compare_diagnostics`. This is a specific property
of those entry points, not a promise that every legacy physical call releases
the GIL. Request arrays must not be presented as mutable native-owned buffers.

## Boundaries and observable result

The [algorithm document](algorithms.md) explains the common kernel. C++ returns
IDs and numerical metrics, not GeoJSON. Python reconstructs the complete directed
line from snapshot geometry, reversing stored shape where needed and checking
endpoints. A same-node path has empty edges and `geometry: null`; no point/line is
invented. W14 [geometry regressions](../../backend/tests/test_week14_routing_geometry.py)
compare roads, segments and full line directly with immutable CSV geometry.

For EU, the producer compiles static turn restrictions into routing states.
An origin uses its neutral state; a destination can have several arrival states.
One target-set search selects the cheapest reachable state. An EdgeId identifies
one directed transition; blocking it is not a physical closure of all transitions
along an OSM road. US hazard/model overlays are not applied to EU. EU ML and final
real-Houston ML acceptance remain unavailable/separate gates.

Build targets are `freight_router_core`, `freight_router_py`,
`freight_router_tests` and `freight_router_benchmark`. See the
[build index](../../cpp-router/README.md), [benchmark evidence](../benchmarks/week-15-router.md)
and [rehearsal](scenario-rehearsal.md). No production kernel, graph format,
bindings, DDL, model registry or endpoint changes are introduced by W15.

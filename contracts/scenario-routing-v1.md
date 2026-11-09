# Participant 2: immutable scenario routing boundary (Week 11)

Additive to route-result-v2, graph-loader-v0 and risk-overlay-v1. The API/SQL
remain participant 3's work from merged PR #41; this document introduces no endpoint.

`ScenarioOverlay(graph, manual_risks, blocked_ids)` owns its data. It binds to
that const graph instance; applying it to another instance is an error. Graph
must outlive use of the overlay. There are no runtime graph mutators. Every
manual risk is finite in [0,1], every ID must exist, and unknown IDs fail before
search, including a same-node route. Reverse directed edges are independent.

Scenario-aware overloads of dijkstra_shortest_path_to_any,
astar_shortest_path_to_any and risk_aware_path_to_any receive RiskField and
ScenarioOverlay. Active risk is manual override (including zero), else the
RiskField model override, else graph base_risk. Blocked edges are excluded.
The objective/metrics/statuses of route-result-v2 do not change. No overlay
equals the old API. Physical distance remains physical, lambda=0 is shortest
under the same blocks. An empty target set is invalid_target. A* retains its
admissible graph heuristic after removing blocked edges.

An additive RouterGraph method is available:

```python
scenario_overlay_path(source, targets, blocked_ids, risk_edge_ids,
                      probabilities, risk_lambda, aware)
```

It accepts a server-composed active risk overlay, as proposed by #41:
the server resolves scenario > model > base before calling this method.
`aware` is strictly a Python bool. IDs and risk/lambda scalars retain all the
validation rules of risk-overlay-v1. blocked_ids must be one-dimensional,
unique, known signed-int64 integers. Inputs are copied before releasing the
GIL for search; graph and request data are never mutated. Old methods retain
their signatures. The HTTP-facing name `scenario_path` is a production alias of
the exact same descriptor. It is assigned after method registration, so #41's
`run_scenario_route` invokes this validated, GIL-releasing implementation without
a Python graph adapter or an API rename. Both names have the same seven arguments
and strict boolean `aware`. Native scenarios require no DB.

The full UI consumes #41's resolve/create/read/compare/result API from main.
It never treats missing Scenario API as a successful baseline simulation.
Manual risk requires dev-mini with a verified nested risk_context; EU stays
shortest/block-only. Published records are immutable; editing creates a new ID.
No-op/empty drafts reset to baseline without posting an empty server scenario.
For exact edge selection the UI labels router transitions explicitly: a single
EU transition is NOT a physical-road closure. Physical selection→all matching
turn-state transitions remains participant 3's integration gate. No raw OSM
archive/ID is rewritten by a request.

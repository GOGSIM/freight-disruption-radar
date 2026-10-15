# Python → C++ risk overlay contract v1

This document fixes the participant №3 side of the Week 7 boundary without reimplementing or
changing participant №2's router. The current `main` binding does not yet expose the required
methods below.

The graph remains a startup-cached `RouterGraph`. Each request supplies two aligned arrays:

```text
edge_ids: list[signed int64]
probabilities: list[finite float in 0..1]
```

Python sorts the pairs by edge ID, rejects duplicate or unknown edges, and keeps the overlay scoped
to the request. C++ must use the graph's `base_risk` for an edge absent from the arrays.

Required pybind methods:

```text
shortest_path_with_risk(source, target, edge_ids, probabilities) -> RouteResult
risk_aware_path(source, target, edge_ids, probabilities, risk_lambda) -> RouteResult
```

Both methods receive the same overlay. The first keeps distance as its optimization objective but
reports metrics from the supplied risks. The second owns the risk-aware cost formula. Python must
not reproduce path search or the cost calculation.

`risk_lambda` is finite and non-negative. At zero, `risk_aware_path` must return the same optimum as
the shortest method. Returned routes must include `weighted_risk` and `max_edge_risk`; edge IDs are
serialized as decimal strings by REST.

Until these methods are present in the loaded native module, a request with `risk_context` fails
with HTTP 503. There is no Python route fallback.

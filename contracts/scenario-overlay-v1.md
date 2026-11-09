# Scenario overlay v1 — proposed integration contract

Owner: №1; API/persistence review: №3; routing review: №2.
This contract does not introduce an implemented HTTP endpoint.

```json
{"graph_version":"dev-mini-v1","overrides":[{"edge_id":"101","blocked":true,"risk_override":null}]}
```

IDs are canonical signed int64 strings. Each directed edge occurs once and must
belong to the selected snapshot. Reverse edges are independent. `blocked` is
boolean; `risk_override` is null (inherit) or a finite number in [0,1], including
zero. A blocked edge remains excluded even when it has a risk override.
No-op overrides (false/null) are omitted. Unknown edges, duplicate IDs and graph
mismatch are errors, never silently ignored. The UI renders a copied GeoJSON
collection and never mutates the base graph. Empty overrides restore baseline.

The preview uses explicitly labelled synthetic dev-mini roads. It does not
persist scenarios or calculate routes. For API integration, resolve the data pack
to network_release_id plus graph_version server-side; graph_version alone is
not a database identity. Validate geometry/selection against that snapshot.
Server derives owner from authentication, never from trusted client input.
Published scenarios and results are immutable; editing creates a new scenario.
A calculation reads one committed scenario snapshot in a transaction and uses
request-local overlays. No UPDATE of core.road_edges or shared risk fields.

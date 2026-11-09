# Scenario API v1 (Week 11)

Local Compose enables this API with `APP_ENV=development` and
`SCENARIO_WRITE_ENABLED=1`; other environments return HTTP 503. Scenarios
are immutable and scoped to the exact `data_pack`, `graph_version` and
`network_release_id` loaded by the router. There are no user accounts or
privacy guarantees in this local demo. Browser requests are accepted only
from the configured local frontend origin.
Request examples are in `contracts/examples/scenario-*.json`; replace the
example scenario UUID with the ID returned by creation.

1. `POST /api/v1/scenarios/resolve-edges` accepts `data_pack`,
   `graph_version`, optional `edge_ids` and optional GeoJSON `polygon`.
   At least one selector is required. The Polygon has one closed exterior
   ring, no holes, at most 128 vertices, WGS84 coordinates, and must not
   cross the antimeridian. Every directed graph edge whose physical
   LineString intersects the polygon is selected. The response returns
   sorted edge ID strings, graph version and network release. A map click
   sends the feature's `edge_id` directly.
2. `POST /api/v1/scenarios` accepts a name, graph identity and 1–500
   overrides. Each override is `{edge_id,blocked:true}` or
   `{edge_id,risk_override:0..1}`. Repeated/unknown IDs fail. Risk overrides
   are supported only for `dev-mini`; blocking works for all ready graphs.
   Creation returns 201 and a UUID. Each request creates a new immutable
   scenario.
3. `GET /api/v1/scenarios/{id}` reads the scenario. No update/delete
   endpoint exists. The database rejects updates/deletes and late override
   inserts after publication.
4. `POST /api/v1/routes/compare` with the existing `scenario_id` field
   executes a request-scoped native overlay. The response body retains the
   v1 route comparison shape. `X-Scenario-Result-ID` identifies the persisted
   outcome. Each call creates a new result. An unreachable path returns 404
   with that header and a persisted `unreachable` status.
5. `GET /api/v1/scenarios/{id}/results/{result_id}` retrieves a result.

Missing IDs return 404; invalid input returns 422; graph identity mismatch
returns 409; disabled scenario API, unavailable DB/native binding or
unsupported risk inference returns 503. Baseline requests without
`scenario_id` retain their Week 10 behavior. The native graph is never
modified by a scenario. EU risk inference remains unavailable.

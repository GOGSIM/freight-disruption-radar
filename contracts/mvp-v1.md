# MVP analytics v1

`GET /api/v1/mvp` reads only PostgreSQL. No fixture fallback, recalculation, or writes.

Required query parameters: `run_id`, `freight_release_id` (positive signed bigint), `assignment_version` (nonblank, max 200 characters), `period_start`, `period_end` (ISO dates, end after start). The freight interval is selected exactly, with an exclusive end. Response schema: [mvp-response-v1.json](mvp-response-v1.json).

The response contains:

- `context`: event identity, source/provenance, network release, graph/impact versions, calculation time and optional `routing_data_pack`.
- `exposure`: the W7 commodity totals for precisely this selection, including temporal overlap and route coverage.
- `layers`: `roads`, `freight`, `hazards`, `affected`, `load`. Each is a FeatureCollection with `total` and `truncated`. IDs are strings. Geometry is WGS84. Each layer is limited to 2000 features, deterministically ordered; totals and exposure are not limited.
- `routes`: up to 200 successful OD assignments relevant to this freight period, with exact source/target node IDs. `routes_truncated` makes the limit explicit.

`load` is calculated from source tables using DISTINCT flow/edge identity. It does not depend on materialized-view refresh timing. Its tonnage is per directed edge; summing all edges double counts flows and is not a freight total.

All database reads share one REPEATABLE READ / READ ONLY transaction. Empty data is distinct from missing context. A selected period with no flows gives empty commodity/zone/load collections and route choices, not fixture values. Non-overlapping event/freight periods are marked explicitly; the UI suppresses exposure totals and charts for that case.

Status codes: 422 for invalid parameters; 404 for missing run/release/assignment context; 503 for unavailable DB, incompatible data or timeout. Internal database errors are not returned to the client.

`routing_data_pack` is always null for the DB dashboard. `routing_unavailable_reason` explains why ML and risk-routing are disabled: the current inference/routing contracts cannot prove the hazard source release and impact calculation identity. Matching the graph, event source key and impact version alone is insufficient after reimporting an event. The UI sends neither ML nor route comparison requests in this state; freight/hazard analytics and stored OD coverage remain available. Re-enabling these features requires release/calculation identity in requests and verified responses throughout the pipeline.

Zone outbound tonnage is aggregated once by origin zone and joined to the union of origins and destinations. Destination-only zones retain zero outbound tonnage; map limits do not alter aggregates.

This freezes the participant 1 addition. It does not replace participant 3's team-wide OpenAPI freeze or real-source end-to-end acceptance.

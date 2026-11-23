# OpenAPI v1 guide

FastAPI generates the REST schema from its Pydantic models. The checked-in
`contracts/openapi-v1.json` is a frozen copy; `backend/tests/test_openapi_snapshot.py`
fails when the application and that copy differ. Local interactive documentation
is at `http://localhost:8000/docs`, and the JSON schema is at `/openapi.json`.
All application endpoints below use `/api/v1`, except the readiness endpoint
`/health/ready`. Paths in the table are shown in full.

| Task | Request | Result |
| --- | --- | --- |
| Check API and DB | `GET /health/ready` | `ok=true` only when required services are ready. |
| Read EU releases | `GET /api/v1/international` | Real GISCO/Eurostat/GDACS snapshot, release IDs, tonne totals and map layers. |
| Predict dev-mini edge risk | `POST /api/v1/risk/predict` | Calibrated or baseline model edge probabilities and model identity, depending on the approved artifact. |
| Compare routes | `POST /api/v1/routes/compare` | Shortest and, when a supported risk context is supplied, safest route. |
| Create a local scenario | `POST /api/v1/scenarios/resolve-edges`, then `POST /api/v1/scenarios` | Snapshot-bound immutable scenario; write access is enabled only in local development Compose. |
| Reopen a result | `GET /api/v1/scenarios/{id}/results/{result_id}` | Persisted route and associated result identity. |
| Search an address | `GET /api/v1/geocoding/search` | Explicit candidates; Photon opt-in, demo catalog local. |
| Validate route points | `POST /api/v1/route-endpoints/resolve` | Identity/coverage/snap validation under explicit operator policy. |
| Inspect one pack | `GET /api/v1/data-packs/{id}/capabilities` | Independent states and reasons for partial environments. |

Example dev-mini risk-aware route:

```json
{
  "data_pack": "dev-mini",
  "origin_node_id": "1",
  "destination_node_id": "6",
  "risk_context": {
    "hazard_id": "dev-mini:noaa:NWS-2026-09-15-HOU-FLOOD",
    "impact_version": "intersects-v1",
    "risk_lambda": 2
  }
}
```

Send it to `POST http://localhost:8000/api/v1/routes/compare` with
`Content-Type: application/json`. Node and edge IDs are decimal strings on the
HTTP boundary to preserve signed 64-bit precision in JavaScript. A successful
local scenario route includes `X-Scenario-Result-ID`; save it with the scenario
UUID to retrieve the same result later. The scenario flow and examples are in
`contracts/scenario-v1.md`.

The API returns a consistent `ApiErrorEnvelope` with a request ID. Typical
statuses are `404` for an unknown entity or unreachable route, `409` for a
snapshot/version conflict or incomplete EU releases, `422` for invalid input,
and `503` when a required DB, model, graph capability or source is unavailable.
EU routes support shortest path and directed-edge blocking, but EU
`risk_context` and `/risk/predict` return explicit unavailability because no
validated pre-event EU model exists. No synthetic US value is substituted.

After changing a public request or response, update the Pydantic model first,
regenerate with `python -m scripts.export_openapi`, review the diff with all
contract owners, and run `python -m pytest backend/tests/test_openapi_snapshot.py`.
Documentation-only W15 work should leave the JSON schema unchanged.

W17 Day 2 adds the three discovery endpoints, optional routing identity headers and
429 mapping. Existing component schemas/route response shapes are preserved; coordinate
validation now rejects boolean/string values. Coordinate requests require explicit
snap-policy configuration, including from older forms; ID-only routing is retained.
See [search, policy and capabilities](geocoding.md) for defaults, setup and limitations.

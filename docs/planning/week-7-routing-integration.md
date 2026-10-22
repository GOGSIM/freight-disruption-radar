# Week 7 — participant 2: frontend request integration

The dashboard and API map send the same `RouteCompareRequest`. The request puts
`hazard_id`, `impact_version`, optional `model_version`, and `risk_lambda` inside
`risk_context`, as required by the backend merged from PR #15. A top-level
`risk_lambda` or an incomplete context fails frontend build validation.
For each of `origin` and `destination`, build validation also requires exactly
one mode: a canonical signed int64 node ID string, or an object with finite
numeric `lat` in [-90, 90] and `lon` in [-180, 180]. Missing or ambiguous
endpoints fail the build before either screen can send the request.

## Default demonstration

The default request is the synthetic `dev-mini` west-to-east route from
`contracts/examples/route-request.json`. Its hazard and impact identities match
`data/sample/dev-mini/ml/risk-features-v1.json`. Both screens label this dataset
as synthetic. `VITE_ROUTE_RISK_LAMBDA` sets its lambda (default `2`; `0` is valid).
Unset, empty and whitespace-only environment values use `2`; an explicit `0`
still disables the risk penalty. Other invalid numeric values fail the build.

The backend still needs a trained model artifact and a matching feature source:
configure `MODEL_ROOT`, `RISK_MODEL_VERSION`, and `RISK_FEATURES_PATH` according
to the participant 3 ML documentation. If they are unavailable, the API reports
the error explicitly. A valid frontend request cannot supply missing model data.
Synthetic inputs test the integration; they do not establish the real-data Week 7 DoD.

## Real OSM or another configured dataset

Set `VITE_MAP_ROUTE_REQUEST` to a complete JSON request before building. Use the
hazard, impact and model identities actually available for that graph. For example,
in PowerShell, replace the context values with your feature export's identifiers:

```powershell
$env:VITE_MAP_ROUTE_REQUEST = '{"data_pack":"osm-houston-downtown","origin_node_id":"8719227769","destination_node_id":"10038109778","risk_context":{"hazard_id":"YOUR_HAZARD_ID","impact_version":"YOUR_IMPACT_VERSION","risk_lambda":2}}'
cd frontend
npm run build
```

The explicit context is preserved, including `risk_lambda: 0` and optional
`model_version`. The map's default roads URL uses this request's `data_pack`.
`VITE_MAP_ROADS_URL` remains available for a custom endpoint. The dev-mini hazard
must not be reused with the OSM graph: the bundled feature export does not contain
OSM features. Do not put secrets in frontend build configuration.

## Conflict resolution and verification

The merge from `main` preserves its risk-predict and risk-overlay documentation,
backend inference service and ML pipeline. The Week 7 route-result link occurs
once in `contracts/README.md`.

Regression checks cover the emitted dashboard request and map config for default,
zero-lambda and custom OSM contexts, rejection of legacy placement, REST schema
validation, and the native shortest/safest path reached by the default request.

The map requires an explicit `safest` variant, matching the dashboard contract:
either `ok` or a fully specified `unavailable` variant. A missing or null
`safest` reports an error and clears route geometry while retaining valid roads.
Native endpoint parsing rejects bool, floating-point and out-of-range IDs;
signed int64 and integer `__index__` objects remain supported.

Probability and lambda parsing uses an explicit real-scalar allowlist, not an
open-ended float conversion. Regression checks cover Python/NumPy booleans,
complex and datetime/timedelta values, nested 0-D/size-one arrays, object arrays,
masked values, custom conversion hooks, input-precision bounds and native graph
reuse after rejection. Valid Python and NumPy integer/floating scalars remain
supported in both overlay methods; NumPy arrays remain valid outer 1-D batches.
Both views also require nonblank string `risk_version` metadata before accepting
routes, with previous route geometry cleared on failure.

The dashboard handles route transport/schema errors independently from the
other API cards: freight, hazards, data packs and prediction remain visible,
while route metrics show unavailability rather than stale results. Refresh can
recover, and a late response from an older refresh cannot replace current data.

The map shows the fixed route's `hazard_id` and `impact_version` separately from
the model's `risk_version`. Event selection changes details only; it does not
recalculate routes, as the UI explicitly states. API provenance comes from the
submitted request; preview provenance always belongs to the bundled route
fixture, even when a custom API request was supplied at build time.

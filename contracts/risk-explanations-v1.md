# Risk explanation v1 — W12 participant 3

`GET /api/v1/risk/explanations/{batch_fingerprint}/{edge_id}` reads an immutable
prediction already captured by the service. It never reruns inference. The
fingerprint uses the same canonical SHA-256 prediction batch algorithm as
`route-risk-diagnostics-v1` in PR #47; a response must match its exact
`context.batch_fingerprint` and a directed segment's `edge_id`.

The response includes data pack, graph and network release, hazard, impact and
feature schema versions, model and calibration versions, prediction/cutoff times,
source release IDs, calibrated probability, explanation method and scale, base
value, and up to five features ranked by absolute contribution. The registry
stores every feature contribution. `top_features` is a display subset, so their
sum alone does not reconstruct the model output.

XGBoost TreeSHAP contributions use the **uncalibrated raw margin**. Logistic
contributions use log odds. Random Forest TreeSHAP uses the probability scale.
The displayed `probability` is the separately calibrated value used by routing;
the threshold is not applied to that value. An explanation describes the model
prediction only. A manual scenario risk override or blocked edge has its own
source and cannot be explained by these factors.

Malformed fingerprint/edge ID returns 422; absent batch or edge returns 404;
unavailable registry returns 503. The endpoint does not accept feature values,
model paths, or client-generated probabilities. See
`contracts/examples/risk-explanation.json` for a synthetic shape example.

The API is operational when the trusted artifact, matching feature export,
PostgreSQL migration and prediction registry are configured. Real Houston
acceptance requires a reviewed external export and compatible PR #47 routing
integration. EU risk remains unavailable.

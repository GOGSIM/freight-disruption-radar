# Week 7 model comparison and inference

## Reproducible candidates

The versioned configuration is `ml/configs/week-6-7-v1.json`. All candidates use random state 42.
The baseline uses median imputation, deterministic one-hot encoding, numeric scaling and balanced
logistic regression. Week 7 adds balanced Random Forest and a real XGBoost classifier.

Selection uses validation average precision, then the lower Brier score, then stable candidate
order. The test partition is evaluated only after selecting and retraining the winner on
train+validation.

On the synthetic 15-row fixture, logistic regression and Random Forest both reached validation AP
1.0; logistic regression won on Brier score (`0.002498` versus `0.007770`). XGBoost validation AP
was `0.666667`. The selected model's synthetic test AP was 1.0 and Brier score `0.000412`. These
numbers are regression evidence only and are not claims about real hazard or freight performance.

## Trusted artifact contract

`model.joblib` stores preprocessing and estimator together. `metadata.json` records model/config/
schema versions, ordered predictor names, transformed feature names, dataset checksum, metrics and
the artifact SHA-256. Loading rejects checksum, schema, model version, config version or feature
order mismatches. Joblib is only used for local trusted artifacts.

The API loads one configured artifact at application startup. It never trains during a request and
never substitutes a fixture model. Missing or incompatible artifacts produce HTTP 503.

## API

`POST /api/v1/risk/predict` accepts only:

```json
{
  "data_pack": "dev-mini",
  "hazard_id": "dev-mini:noaa:NWS-2026-09-15-HOU-FLOOD",
  "impact_version": "intersects-v1",
  "model_version": "optional-exact-version"
}
```

Client-supplied feature values are rejected. The service resolves graph version from the loaded
pack and returns string edge IDs with finite probabilities in `[0, 1]`.

To enable the service, set `MODEL_ROOT`, `RISK_MODEL_VERSION` and `RISK_FEATURES_PATH`. For example,
`MODEL_ROOT=ml/artifacts`, with the artifact located at
`ml/artifacts/<RISK_MODEL_VERSION>/`.

`RISK_FEATURES_PATH` uses the versioned `risk-feature-export-v1` envelope. It lists known hazards
separately from their graph/impact calculations, and every calculation has an explicit `ready`,
`pending` or `failed` status. This prevents an absent export row from being mistaken for a valid
calculation with no affected roads:

- an unknown hazard returns HTTP 404;
- a known hazard with no calculation, or a `pending`/`failed` calculation, returns HTTP 503;
- only a `ready` calculation may return HTTP 200 with an empty `edge_risks` array.

The committed `dev-mini` file is synthetic contract data. An external-data adapter must preserve
the same three states when it replaces the JSON repository.

`POST /api/v1/routes/compare` optionally accepts `risk_context`. Python builds an immutable
request-scoped `EdgeId → probability` overlay and passes it to the native contract. Missing edge
overrides are deliberately left to C++ `base_risk`; Python does not implement path search or the
risk-weighted cost formula.

The current `main` pybind module reports risk metrics but does not expose
`shortest_path_with_risk` or `risk_aware_path`. Risk-aware requests therefore fail explicitly with
HTTP 503 until participant №2 exposes the agreed methods. Shortest-only requests remain backward
compatible; Python does not substitute its own routing implementation.

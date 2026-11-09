# Week 10 EU risk-feature compatibility audit

| `risk-features-v1` input | EU POC status | Consequence |
|---|---|---|
| Hazard type, event UTC, severity, geometry confidence | GDACS event and centroid available | Centroid does not prove road impact; a reviewed impact calculation is required. |
| Impact method, buffer and `impact_version` | No EU calculation | Cannot produce a ready feature export. |
| Road class, edge length, `network_release_id`, `graph_version` | EU OSM graph is participant №2's pending deliverable | Cannot reuse US graph feature values. |
| Edge-level baseline tonnage, freight release, assignment version, period | Real country-level Eurostat flows loaded by №3 only after №1 zone mapping; OD routes pending №2 | Country OD volume cannot be asserted on a specific road without an explicit representative assignment and coverage label. |
| `baseline_value_usd` | Eurostat source has no monetary value | Keep `NULL`; never infer USD or zero from missing observations. |
| Commodity count | NST GT01 and GT04 map to internal categories after №1 review | Count only mapped categories within the exact release and period. |
| `freight_feature_at ≤ feature_cutoff_at` | Freight period is 2024; GDACS events are July 2024 | Annual observation is not demonstrably known at event time, so using full-year freight as a pre-event predictor would leak future information. |
| Trained model and calibration | Existing artifact is synthetic US `dev-mini` only | No EU scientific validity or safe-route inference claim. |

The existing `PostgresFeatureRepository` explicitly supports only `dev-mini`.
The Week 10 EU pack is rejected for risk inference with HTTP 503 even if an EU
graph becomes routable. A future EU model requires historical pre-event freight
data, release/calculation identity throughout the API, approved feature export,
temporal evaluation and separate validation. An empty completed impact result
must be distinguished from an absent or pending calculation.

# Weeks 6–7 participant №3 status — project-wide DoD incomplete

## Delivered in this branch

- typed v0/v1 feature rows and frozen proxy-target builder;
- leakage audit and grouped chronological 60/20/20 split;
- Logistic Regression, Random Forest and XGBoost experiments from a versioned config;
- trusted joblib artifact plus checksum/metadata validation;
- `build-features`, `audit-leakage`, `train` and `compare` CLI commands;
- startup-loaded batch inference and `POST /api/v1/risk/predict`;
- explicit feature-export states for unknown hazards, unavailable calculations and completed empty
  impact sets;
- optional route `risk_context` and a request-scoped overlay adapter for the agreed native
  boundary;
- synthetic fixtures, REST contract fixtures and unit/contract/integration-adapter tests.

## Explicitly not duplicated

No database table/view design, Alembic migration, C++ graph/routing implementation or frontend
code is included. The feature repository boundary is ready to be replaced by participant №1's
approved PostGIS query. Merged PR №13 provides C++ risk metrics and `RiskField`, but its pybind
module does not export the required overlay/risk-aware path methods. This branch does not add C++
code owned by participant №2.

## Verification status

The committed synthetic fixture passes its leakage audit and trains all three candidates
deterministically. Existing shortest-route behavior remains unchanged when `risk_context` is
absent. Adapter tests demonstrate the intended shortest `[101,103,105]`, safer `[107,109,111]`,
and identical paths when `risk_lambda=0` through a contract-faithful fake native object. Existing
native CI covers FastAPI → pybind → C++ shortest routing, but not the ML overlay path.

This participant-scoped report does not claim the project-wide Week 7 data gate. The committed
training and inference inputs are explicitly synthetic. A DB-backed feature repository and a real
external-data provenance/metrics report still require participant №1's approved feature source;
the JSON boundary reports unavailable states explicitly rather than silently falling back. A full
DB → model → pybind → C++ claim is therefore intentionally not made by this report.

## Merge gates

- green Python, C++, frontend and Docker CI;
- real external-data provenance/report, not synthetic metrics;
- review by participant №1 for feature semantics and by participant №2 for the overlay contract;
- DB-backed E2E enabled after the approved feature query/export exists;
- native ML-overlay E2E enabled after participant №2 exposes the agreed pybind methods.

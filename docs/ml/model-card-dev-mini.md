# Model card: synthetic dev-mini edge risk

**Active demo artifact.** `Dockerfile.api` builds this artifact during the API
image build from `data/sample/dev-mini/ml/historical-source-v1.jsonl`. The model
serves only the `dev-mini` graph with PostGIS-backed features. The artifact is
generated locally and is not committed to Git.

## Intended use and target

The output is an edge-level probability for the `high_impact_proxy` label. It
helps demonstrate risk weighting in route comparison. The label is based on
estimated freight exposure and hazard severity; it is not an observed truck
delay, loss, flood footprint or carrier decision. The router uses probabilities,
not thresholded classes. An unsupported graph or mismatched model/feature
identity must fail explicitly.

## Data and training

- The committed source has **15 synthetic hazard × road-edge observations**.
  Features use `risk-features-v1`: hazard type/severity, geometry confidence,
  impact method, road class/length, event month, baseline tonnage/value and
  commodity count. Features must be known by the hazard observation cutoff.
- Training uses a grouped chronological 60/20/20 split: 9 train, 3 validation
  and 3 untouched test observations. The Docker image runs `ml.cli train`,
  which fits one logistic-regression baseline. This is distinct from the
  separate W12 Houston candidate workflow.
- A local reproduction on 17 November 2026 selected model version
  `logistic_regression-risk-features-v1-8a589c370f0b`, dataset SHA-256
  `74f67a8f85faa5e0b3642e709b7be7db747bf64419ff1e93e23ccb48713aab72`.
  The generated report recorded validation average precision `1.0`, Brier
  score `0.00250`; test average precision `1.0`, Brier score `0.000412`.
  These values on three validation and three test rows measure only the demo
  pipeline and cannot establish real-world model quality.

Reproduce the build with `python -m ml.cli build-features --input
data/sample/dev-mini/ml/historical-source-v1.jsonl --output
data/processed/w15-model-features.jsonl`, then `python -m ml.cli train --dataset
data/processed/w15-model-features.jsonl --artifact-dir ml/artifacts/w15-check
--report data/processed/w15-model-report.json`.

## Limitations and review

W16 reproduction confirmed a serialization distinction: the values above were
generated on Windows with CRLF feature JSONL. The unchanged Linux image writes LF,
giving dataset SHA-256 `9f02d6f7bd25c9a62b17c1cfa2e7b63603ca5017314b03d3d341841f7b4ce1ec`
and model `logistic_regression-risk-features-v1-dcba55ddd2bb`. The normalized LF
content is identical. See [source integrity](../release/week17-freeze.md); reports
record the actual byte identity rather than claiming one cross-platform model ID.

The proxy label shares ingredients with some input features, and the tiny
synthetic sample has narrow geography and hazard coverage. Scores must not be
presented as validation on real freight operations. No EU model is approved:
the country-level annual Eurostat total cannot be assigned to an event-time
road edge without reviewed route and temporal evidence. A real Houston W12
artifact requires its own external historical export, checksum, calibrated
model, held-out evaluation and integration acceptance; those materials are
not part of this demo artifact. See the [Houston evaluation requirements](../../README-ML.md#calibration-and-the-houston-pipeline)
and [EU feature compatibility](week-10-eu-compatibility.md).

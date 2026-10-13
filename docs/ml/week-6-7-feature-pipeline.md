# Weeks 6–7: historical edge-risk feature pipeline

## Scope

Participant №3 owns the Python feature, training, artifact and inference layers. This branch does
not define `hazard_road_impacts`, OD assignments, `mv_edge_freight_load`, or C++ routing logic.
Those are explicit adapters for the approved outputs of participants №1 and №2.

An observation is one `hazard_event × road_edge` pair at `hazard.start_at`. Every row records the
data pack, hazard and edge IDs, observation/cutoff timestamps, source and network release IDs,
graph version, impact version and feature schema version.

## Feature schemas

`risk-features-v0` contains only information available at event start:

- hazard type, severity and geometry confidence;
- impact method and buffer;
- road class, edge length and event month.

`risk-features-v1` adds pre-event freight load: baseline tonnage, value and commodity count. Its
`freight_feature_at` must be less than or equal to the event cutoff. A later timestamp is rejected
by schema validation before training or inference.

The target inputs are prefixed with `target_` and excluded from the predictor allowlist. The frozen
`high_impact_proxy` rule is unchanged from `target-definition.md`: tonnage at least 100,000, value
at least USD 200 million, or severity at least 0.75 with at least two affected edges.

## Dataset provenance

`data/sample/dev-mini/ml/historical-source-v1.jsonl` is a committed, synthetic test fixture. It
contains 15 observations from 2025-01-01 through 2026-03-01, with 7 positives and 8 negatives.
Its SHA-256 is `15ebdf7733ca294c851fa8da1bcbe2e069e2aa47f8d687cbd5e748d3a1e429c6`.
It exists only for deterministic tests and must not be used for scientific conclusions.

Real NOAA/FEMA/GDACS + OSM/FAF exports are normalized to the same source schema and written under
ignored `data/processed/`. A real-data report must record upstream releases, query/export time,
period, checksum, row count and class balance before this work can satisfy the external-data gate.

## Leakage audit and split

The mechanical audit checks the predictor allowlist, consistent schema versions, equal event and
cutoff times, and pre-cutoff freight timestamps. The temporal split groups all rows of a hazard,
sorts hazards by event time and assigns 60/20/20 to train/validation/test without shuffle. Every
partition must contain both target classes.

For the synthetic fixture the split is 9/3/3 rows. The audit returns no issues. These facts prove
pipeline behavior, not model validity.

## CLI

```powershell
python -m ml.cli build-features `
  --input data/sample/dev-mini/ml/historical-source-v1.jsonl `
  --output data/processed/week-6-7-features.jsonl

python -m ml.cli audit-leakage `
  --dataset data/processed/week-6-7-features.jsonl `
  --report data/processed/week-6-7-leakage.json

python -m ml.cli train `
  --dataset data/processed/week-6-7-features.jsonl `
  --artifact-dir ml/artifacts/week-6-baseline

python -m ml.cli compare `
  --dataset data/processed/week-6-7-features.jsonl `
  --artifact-dir ml/artifacts/week-7-selected `
  --report data/processed/week-7-comparison.json
```

Both output roots are ignored by Git.

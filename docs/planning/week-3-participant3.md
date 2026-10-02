# Week 3 — participant 3

Owner: participant №3, Python Backend / ETL / ML.

## Done

- Added a FAF provider with `extract`, `validate`, `normalize`, and `load`.
- Added deterministic provenance:
  - synthetic release key;
  - input file SHA-256;
  - stable ingestion run ID.
- Added an idempotent JSON staging store for W3 until the DB schema owner lands
  freight-flow persistence tables.
- Added CLI support:

```sh
python -m etl.cli ingest faf --manifest data/sample/dev-mini/manifest.yaml
```

- Added tests for:
  - idempotent re-ingest;
  - freight summary generation;
  - stable synthetic release key;
  - invalid-row rejection before load.
- Updated `hazard-exposure.json` so the standalone mock matches the corrected
  `demo-state` exposure: both FOOD and CHEM flows are counted once.
- Froze the first MVP ML target rule in `docs/ml/target-definition.md`.
- Wrote the W3 EDA note in `docs/ml/w3-eda.md`.

## Not Done Yet

- Official FAF data is not present in the repository.
- PostgreSQL freight-flow tables are not in the current `main` migration; W3 uses
  a local idempotent staging store until the schema lands.
- Full DB CI could not be reproduced locally without Docker/Alembic in PATH.

## Interface For №1 And №2

- №1 can replace the JSON staging store with PostgreSQL persistence using the
  same normalized `FreightFlowRecord` fields.
- №2 can rely on the corrected exposure assumption: multiple commodities sharing
  one O-D baseline route are counted once per flow, not once per impacted edge.

# Week 3 EDA — participant 3

Status: first Python ETL/EDA slice over the local FAF-shaped freight-flow data.

## Input

- Manifest: `data/sample/dev-mini/manifest.yaml`
- Flow CSV: `data/sample/dev-mini/freight_flows.csv`
- Provider: `etl.providers.faf.FafProvider`

The repository does not contain a downloaded official FAF extract yet. The W3
provider is written so the same pipeline can ingest a real FAF-shaped CSV once
that file is added outside Git or mounted into the environment.

## Command

```sh
python -m etl.cli ingest faf \
  --manifest data/sample/dev-mini/manifest.yaml \
  --state-path data/processed/w3-faf-state.json \
  --summary-json data/processed/w3-freight-summary.json \
  --eda-json data/processed/w3-eda.json
```

`data/processed` is intentionally ignored by Git; it is a reproducible local
artifact, not source code.

## Observations

| Metric | Value |
|---|---:|
| flow_count | 2 |
| od_pair_count | 1 |
| commodity_count | 2 |
| total_tonnage | 150000 |
| total_value_usd | 240000000 |
| max_flow_tonnage | 90000 |

Commodity split:

- FOOD: 90000 tons
- CHEM: 60000 tons

## W3 Decision

For the MVP target, use road-edge impact grain and mark an observation positive
when one of these conditions is true:

- exposed_tonnage >= 100000;
- exposed_value_usd >= 200000000;
- hazard_severity >= 0.75 and affected_road_edge_count >= 2.

The current `haz-1` fixture is positive only after both FOOD and CHEM flows for
the affected O-D assignment are counted once. This resolves the earlier mismatch
where the standalone exposure fixture counted only FOOD.

## Follow-Up For Real FAF

- Add an external manifest/data pack outside Git or with only metadata tracked.
- Confirm official FAF field mapping into `flow_id`, zones, commodity, tons and
  value.
- Recompute thresholds on the larger pack before claiming production readiness.

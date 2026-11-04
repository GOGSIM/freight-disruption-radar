# Week 9 — participant №3 handoff

Tracking: [issue #26](https://github.com/GOGSIM/freight-disruption-radar/issues/26) and [ADR-0001](../adr/0001-week9-freight-provider.md).

## Contract and ownership

`FreightProvider` shares the existing `BaseProvider` lifecycle. Both FAF and
Eurostat normalize into `FreightFlow`: source row ID, source zone/commodity
codes with coding schemes, metric tonnage, optional period, and nullable
monetary value/currency/price basis. Source-specific input names stay in their
adapters. FAF's `dev-mini` lacks a period, so the normalized period remains
unknown rather than fabricating dates. A later PostgreSQL loader must require
an explicit valid interval and map zone and commodity codes for its release.

The Week 3 FAF CLI, summary/EDA and staging JSON keys are preserved. Eurostat
v0 parses a pinned local JSON-stat 2.0 `road_go_cta_gtt` extract. It is
cross-trade only. One `THS_T` unit becomes 1000 metric tonnes; total-category,
flagged, missing and invalid cells are counted as rejections. Detailed NST 2007
codes are `GT01` through `GT20` and remain source codes; `TOTAL` is excluded.
The transport-type selection must choose either `TOTAL` or its components
(`OWN`/`HIRE`) to avoid double counting. Monetary fields remain null. No Eurostat pack can route
until a compatible graph exists. Participant №1 can use the coding schemes,
nullable monetary fields and `planned` pack in the future EU schema/selector.
Participant №2 continues to see only the two loaded graph packs through the
native router registry.

## Reproducibility

The input file, not the live API response, is the run input. Its hash and size
are compared with the manifest when pinned. Eurostat run/release IDs depend on
manifest selection and exact input bytes. The CLI report includes the dataset,
selection, source URL, retrieval timestamp if supplied, manifest version,
input SHA-256/size, counts and rejection reasons. The committed JSON-stat file
is hand-authored and marked synthetic; it proves parser behavior, not EU data
acceptance. For a real extract, pin URL, exact bytes, size, SHA-256 and retrieval
time in a separate manifest; keep the raw file outside Git.

## Commands

```powershell
uv run python -m etl.cli ingest faf --manifest data/sample/dev-mini/manifest.yaml --state-path data/processed/faf-state.json --report-json data/processed/faf-report.json
uv run python -m etl.cli ingest eurostat --manifest data/sample/eurostat-cross-trade-v0/manifest.yaml --input data/sample/eurostat-cross-trade-v0/observations.json --state-path data/processed/eurostat-state.json --report-json data/processed/eurostat-report.json
uv run pytest etl/tests backend/tests/test_app.py backend/tests/test_openapi_snapshot.py -q
```

## Week 8 integration gate

PR #23 and #25 were open at the start of this work. After their merge, rebase,
rerun Python/native/frontend and Docker clean-start checks, and verify the
frozen OpenAPI snapshot on the combined tree. This change does not enable the
DB dashboard's ML/risk routing; PR #23 intentionally disables it until hazard
release and calculation identity can be proven end to end.

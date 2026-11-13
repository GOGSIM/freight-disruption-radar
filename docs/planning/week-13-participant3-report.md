# W13 participant 3 — implementation and measurement handoff

## Baseline and boundaries

Branch `codex/week13-participant3-performance` starts at main `d276df7` (W12
PRs #50 and #51). PR #47's route diagnostics and PR #49's router benchmark remain
separate. The W13 work adds no REST endpoint and does not change calibrated
probabilities used by routing. The W12 validation-F1 threshold remains frozen.

The ignored real Houston historical export, held-out feature export, and trusted
W12 artifact are absent locally. Consequently **no Houston API/ML performance or
scientific acceptance numbers are claimed**. The local synthetic measurements
below exercise the implementation and measurement method only.

## Changes

- `RiskModelService.predict_many` validates all hazard contexts before inference,
  combines their rows for one probability and explanation pass, then records
  separate immutable batches with their existing per-hazard transaction boundary.
  The `ml.cli infer-batch` command consumes a JSON array of existing risk context
  fields using the same trusted `RISK_*` configuration as the API.
- `JsonFeatureRepository` indexes validated hazard and calculation identities
  once at load time. `PostgresFeatureRepository` limits the freight baseline to
  impacted edges and preaggregates route values once per edge and release. The
  query still runs inside the existing repeatable-read, read-only transaction.
- `ml.cli week13-errors` validates the Houston export and artifact checksum,
  evaluates **validation** rows only, reports FP/FN and hazard/road slices, and
  repeats W12's exact F1 threshold selection. It does not rewrite an artifact.
- `scripts.profile_week13` captures raw samples, median/P95, input hashes,
  environment, and the source revision for `api`, `etl`, `batch`, and `sql`
  workloads. SQL mode checks old/new result equivalence before alternating
  `EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)` runs.

## Local measurements (synthetic/ETL method checks)

All samples were measured on one Windows/Python 3.11 machine, with 3 warmups
and 30 samples for batch inference. The ignored synthetic export duplicates one
dev-mini ready hazard into 20 distinct hazard identities; registry persistence
was off for timing. Sequential `predict()` is the **before strategy**, and
`predict_many()` is the **after strategy** on the same code and model:

| 20-hazard workload | Median | P95 |
|---|---:|---:|
| Sequential | 4.588 ms | 4.814 ms |
| Batched | 0.440 ms | 0.478 ms |

This measures dispatch/model-call overhead for tiny synthetic rows, not Houston
throughput or an API speedup. `data/processed/w13-batch-synthetic.json` holds
the raw samples locally and is intentionally ignored by Git.

The pinned GDACS extract is real source data, but ETL was profiled with a dry
run (no PostgreSQL load), alongside 15 dev-mini feature observations. Ten
samples after two warmups gave extract median/P95 0.666/0.849 ms and feature
build 0.524/0.851 ms. A second run gave 0.531/0.573 ms and 0.429/0.456 ms.
No ETL code changed between runs; the difference is run-to-run/cache variation,
not a claimed speedup. Raw samples are in ignored `w13-etl-current.json` and
`w13-etl-after.json` under `data/processed`.

## Acceptance still requiring the real environment

1. Install backend extras (including Uvicorn), provide the reviewed Houston
   historical export, held-out feature export, matching W12 artifact, and a
   migrated PostgreSQL/PostGIS database. Run `week13-errors` and check that
   `threshold_matches_w12` is true; investigate any mismatch before proposing
   an artifact change. Never tune on test rows.
2. Run `profile_week13 api` for `/api/v1/risk/predict` with the trusted Houston
   configuration. After PR #47 is merged or temporarily integrated, run the
   same profiler for `/api/v1/routes/compare-diagnostics`. Cold scope includes
   Uvicorn startup; warm scope is HTTP request/response. Stage samples are
   separate direct service calls and must not be summed as HTTP latency.
3. Run `profile_week13 sql` on a ready dev-mini impact run. It rejects any
   changed feature values and records old/new plans and execution times. Local
   PostgreSQL and Docker were unavailable, so the SQL rewrite is not yet
   empirically accepted. Have participant 1 review its plan and release scope
   before merge; add an index only if measurements justify it.
4. Run the migrated registry tests, frozen OpenAPI snapshot, full ML/API suite,
   and temporary #47 integration. Repeat relevant checks when #47 lands. #49
   is a methodology reference; this branch does not alter its native router.

The SQL comparison deliberately uses `main:ml/inference/postgres.py` as the
before query, so keep that reference available when running the benchmark.

## Verification on 13 November 2026

- W13 branch `e6e8bc3`: 54 passed, 2 skipped and 1 deselected in the ML,
  OpenAPI, and W12 registry/explanation selection; Ruff, compilation and diff
  whitespace checks passed. The deselected W12 CLI test requires `shap`, which
  is not installed in the local Python environment; its failure was reproduced.
- Pairwise Git merge trees with PR #47 head `be7cc77` and PR #49 head `7428719`
  were clean. A temporary, uncommitted merge of #47 with this branch passed 23
  targeted W13, feature-repository, and OpenAPI tests; the temporary worktree
  was removed. This does not verify the native paired endpoint at runtime.
- Local HTTP timing did not run: the local Python environment lacks Uvicorn,
  and its existing FastAPI `TestClient` requests hang. A temporary PostgreSQL
  cluster could not finish initialization; no SQL plan or DB registry test is
  claimed as passed. The profiling commands and correctness guard are ready
  for the configured integration environment.

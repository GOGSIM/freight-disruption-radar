# W14 participant 3 — regression and clean restore

## Baseline and boundaries

Implementation branch `codex/week14-participant3-regression-restore` starts at
PR #52 head `d977cec0e349b6b7709ecca2c16531832e4cf62a`. At implementation
start, `main` was `d5f84bc584ada7aca4cccbf4c72bf08f25aed99c` and PR #53
was `8e6233ab39ebc080150b4b1c064a1da40d9f7400`; both #52 and #53 were
open. #52 supplies batch inference, feature SQL and the pinned SQL baseline.
#53 supplies a separate DB benchmark and index candidate, not an applied schema
change. W14 adds no REST endpoint or production DB migration.

The ignored Houston historical/held-out exports and matching trusted W12
artifact are unavailable locally. Synthetic reproducibility and restore checks
prove code behavior, not real-data model quality or Houston throughput. The
real-data and production SQL acceptance gates from #52 remain open.

## Added checks

| Requirement | Regression / execution | Expected evidence |
| --- | --- | --- |
| ETL external failure | `etl/tests/test_week14_source_failures.py` | Timeout, HTTP error, truncated/changed bytes and invalid existing file never publish an unverified release |
| ML reproducibility | `ml/tests/test_week14_reproducibility.py` | Two W12 runs agree on split, winner, threshold, artifact/held-out checksums, probabilities and validation error report; analysis does not rewrite artifact |
| W13 batch identity | `ml/tests/test_week13_batch.py` | Two nonempty hazards keep distinct fingerprints and explanation/feature lineage when input order changes |
| Restore consumer | `backend/tests/test_week14_restore_checkpoint.py` | Verification reads saved route and explanation without invoking prediction and rejects a registry/artifact checksum mismatch |
| W13 feature SQL | `scripts/verify_week14_sql.py` in `week14-restore` CI job | Old and optimized SQL return identical impacted-edge values in one repeatable-read, read-only PostGIS transaction; EXPLAIN plans are saved |
| Clean migration | `week14-restore` CI job | New separate PostGIS DB completes upgrade, downgrade to base and repeat upgrade |
| Clean restore | `scripts/verify_week14_restore.py` and `week14-restore` CI job | Source `pg_dump -Fc`, new isolated target project with empty analytics schema, `pg_restore`, identical artifact/source checksums, Alembic revision, and one saved ML-aware blocked scenario with its prediction/explanation |

The restore job uses `freight-w14-source` and `freight-w14-target` project names
on an ephemeral CI runner. It stops the source before starting the target, checks
the target is empty, then replaces the PostGIS image's preloaded default DB with
an empty `template0` database before restoring the full custom-format dump. The
target API starts without bootstrap or seeding. Capture creates a dev-mini
ML-aware blocked-edge scenario, verifies its `safest` route, and captures that
route's prediction batch and explanation. Verification checks the saved result,
model registry checksum and explanation without a prediction call.
Only these two CI project volumes are removed by the job cleanup. A restart on
the source volume does not count as restore. The local command pairs are:

```text
python -m scripts.verify_week14_restore capture /tmp/week14-checkpoint.json
python -m scripts.verify_week14_restore verify /tmp/week14-checkpoint.json
```

Run each command inside its respective API container, with the JSON checkpoint
copied outside the source container before stopping it. The CI workflow performs
the intervening dump, checksum, empty-target check and restore.

## Verification and open gates

On Windows/Python 3.11 on 16 November 2026, the new ETL/ML regressions passed:
`10 passed`; the restore verifier's isolated test passed: `1 passed`. The ETL/ML
selection excluding two `shap`-dependent tests passed: `132 passed, 4 skipped,
2 deselected`. Python compilation, Compose configuration and YAML parsing passed.
The local Python environment lacks `shap`; the pre-existing W12 CLI test fails
when the selected random forest attempts SHAP explanation. A broader backend
run stalled in its existing `TestClient` path and was stopped, so no full local
pytest success is claimed. The Docker daemon is unavailable locally, so no
PostGIS, migration, SQL `EXPLAIN` or restore result is claimed before CI.

The first complete CI run after the restore fixes passed all **9/9 jobs** on
code head `df99dc81be75d6a3acbfad6ee881f8bcfe0a8030`:
[bootstrap-ci #183](https://github.com/GOGSIM/freight-disruption-radar/actions/runs/43859291447).
Its `week14-restore` job passed the empty-DB migration cycle, old/new SQL
equivalence with `EXPLAIN`, full dump/restore and persisted API/ML checkpoint.
The job uploaded `week14-regression-evidence` with SQL plans and the checkpoint.
That run used a base-only blocked scenario; the ML-aware checkpoint requires
the subsequent exact-head CI listed on PR #55.

Before merging W14, repeat the affected checks if #52 or main changes, and
review the restore job's dump/checkpoint hashes and route/ML assertions.
Participant 1 reviews the SQL result
and DB backup/restore evidence; participant 2 verifies the routing/UI result
against the same checkpoint. The #53 index candidate requires its own measured
production adoption decision and is not applied by W14.

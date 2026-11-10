# W12 participant 3 — implementation and acceptance

Branch: `codex/week12-participant3-final-ml-explanations`, based on main
`0f1102fa7223c12e30983236dbd24a4c33c86eda` after PR #44/#45. PR #47 is
open and its commits are not copied into this branch.

## External Houston export contract

The ignored historical JSONL contains `FeatureObservation` rows for
`osm-houston-downtown`, graph `osm-houston-downtown-20261012`, network release
`2026101201`, and `risk-features-v1`. The ignored JSON manifest must contain
`data_pack`, `graph_version`, `network_release_id`, `dataset_sha256`, `row_count`,
`source`, `retrieved_at` (timezone aware), `source_release_ids`,
`provenance_kind: external`, and `upstream_version`. Every edge must belong to
the published directed Houston graph. The graph was captured on 2026-10-12;
observations earlier than that fail the acceptance audit. Freight feature times
must precede their hazard cutoff. Missing freight coverage fails rather than
being converted to zero.

The trainer needs at least 12 distinct hazards and both target classes in every
chronological partition. It uses 50% train, at least 15% calibration, at least
15% validation, then the remaining hazards for untouched test. Candidate selection
uses validation AP then Brier score; Platt sigmoid is fit on the calibration
partition; validation F1 determines the decision threshold. The router always
receives calibrated probabilities, never thresholded labels. Test metrics are
computed once. The target remains `high_impact_proxy`, not actual truck delay.

```powershell
python -m ml.cli week12-final `
  --dataset data/processed/week12-houston-history.jsonl `
  --manifest data/processed/week12-houston-manifest.json `
  --artifact-dir ml/artifacts/week12-houston `
  --features-output data/processed/week12-houston-heldout.json `
  --report data/processed/week12-houston-report.json
```

The command emits a label-free inference export for held-out hazards, a trusted
artifact with checksum/selection/calibration metadata, and a report. It does not
add these files to Git. To run the disposable Compose checkpoint, set
`W12_FEATURES_PATH` and `W12_ARTIFACT_DIR` to their absolute host paths and use
`docker compose -f compose.yml -f compose.week12.yml ...`. The override mounts
the prepared export and artifact read-only; PostgreSQL stores prediction batches,
edge values, lineage and explanations. Do not point the real Houston checkpoint
at the image's synthetic dev-mini artifact.

## Handoff and remaining gates

The Explanation API contract and synthetic example are in
`contracts/risk-explanations-v1.md`. Participant 1 can use the selected segment's
directed `edge_id` and the route's `batch_fingerprint` to open it. SHAP describes
model output, while manual override and blocking remain distinct in the UI.

PR #47 currently hardcodes incomplete lineage/explanation status and restricts
the paired diagnostic endpoint to dev-mini. After its merge, update that new
endpoint to use the shared fingerprint helper, verified Houston model and
feature-export identity, registry/calibration lineage, and explanation link.
Keep the previous route response shapes and EU risk guard unchanged. Then run the
real Houston hazard → prediction → explanation → safe route → block → reroute
checkpoint through API/native/UI and persisted reload. Until the external
export, compatible route endpoint, and real PostgreSQL/Compose run exist, the
scientific and team checkpoint remain open. Synthetic fixtures prove behavior
only.

## Verification on 2026-11-10

- `pytest ml/tests backend/tests/test_openapi_snapshot.py
  backend/tests/test_week12_explanation_api.py
  backend/tests/test_week12_houston_guard.py -q`: 49 passed, 4 subtests.
- W12 registry test against disposable local PostgreSQL 16: 1 passed; direct
  migration upgrade, downgrade and repeat upgrade passed. PostGIS was not
  installed locally, so the full Alembic chain is a CI gate.
- Ruff on changed Python modules, `git diff --check`, Python compilation,
  frozen OpenAPI snapshot and `docker compose ... config --quiet` passed.
- Docker daemon was unavailable. No real Houston export was present in the
  workspace. No real-data metrics, complete native/API/UI checkpoint, or
  exact-head GitHub CI outcome is claimed.
- Temporary uncommitted integration of participant 3 `119ff5a` with PR #47
  `38c66d9` merged without text conflicts. Its newly built Release pybind
  passed the W12 boundary tests (40 passed), and the full combined Python/native
  suite passed (332 passed, 91 skipped, 44 subtests). Combined frontend
  typecheck, 138 tests and production build passed locally on Node 26; CI's
  required Node 24 and the real PostGIS/Compose run remain pending. The
  integration worktree was removed; PR #47 commits remain outside this branch.

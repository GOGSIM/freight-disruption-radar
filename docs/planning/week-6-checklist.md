# Week 6 — participant 1

Updated 2026-10-15. Branch `week-6`, PR #16. W5 review fixes merged,
including MultiPoint, provider methods and nullable severity API responses.

## Implemented

- [x] Alembic revision 202610150001: impact runs, snapshot-aware impacts FKs,
  calculation function and atomic saved-result refresh.
- [x] Both intersects and dwithin; duplicate geometries do not duplicate edges.
- [x] Versioned method/radius, snapshot identity, completed zero-result runs.
- [x] GET /api/v1/impacts reads DATABASE_URL, no synthetic fallback on failure.
- [x] Main frontend build includes impacts page, dashboard link and API URL config.
- [x] Local static server no longer depends on Postgres.app, viet or port 5433.
- [x] SQL tests and migration rollback/upgrade included in CI.
- [x] W5 merge resolves the previously reported contracts/README.md conflict.

## Local verification

- PostGIS migrated_impacts: PASS (both methods, graph isolation, repeated refresh,
  zero hits, atomic failure, removal of stale saved rows).
- W6 downgrade to W5: impact table absent; re-upgrade and SQL: PASS.
- W2/W4 DB tests: 7 passed.
- Actual saved-summary DB query and Pydantic response validation: PASS.
- API/contract tests: 10 passed; frontend existing suite: 40 passed; build passed.
- Old learning saved-result check was previously confirmed by user screenshot;
  it is separate from the new migrated schema.

## Remaining team acceptance

- [ ] Confirm the new GitHub CI run and reviewer approval.
- [ ] Run real NOAA/FEMA/GDACS + selected road snapshot through the shared pipeline.
- [ ] Coordinate integration with routing Week 7 (separate branch).

The API exposes summaries of saved runs, not a full edge export or automatic ETL
scheduler. Complete team W6 acceptance on real data is not claimed by synthetic tests.
See database/docs/week-6-calculation.md for setup and the old learning DB boundary.

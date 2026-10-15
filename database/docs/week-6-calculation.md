# W6 — spatial calculation and saved impacts

Updated 2026-10-15. Install through `alembic upgrade head`, revision
`202610150001` after W5 `202610140001`. `database/ddl/005_impacts.sql` is the
reviewable SQL; the migration contains a frozen copy. Do not run the DDL again
on an already migrated database.

## Calculation and persistence

`analytics.affected_roads(hazard_id, network_release_id, graph_version, method,
buffer_m)` returns directed edges once across all event geometries. Intersects
uses geometry; dwithin uses geography in metres. Radius must be finite and
nonnegative, and zero for intersects. Unknown events, missing event geometry
and missing node snapshots raise errors.

`analytics.refresh_impacts(hazard_id, network_release_id, graph_version,
impact_version, method, buffer_m)` persists the result atomically and returns
its run ID. Example with existing IDs chosen from your database:

```sql
SELECT analytics.refresh_impacts(
    :hazard_id, :network_release_id, :'graph_version',
    'intersects-v1', 'intersects', 0
);
```

Run this through the DB operator/ETL, not an unauthenticated HTTP endpoint.
A run is unique by event, network release, graph version and impact version.
Changing method/radius requires a new impact version. Row locking serializes
refreshes of the same run. Zero matches still leave a completed run; no run
means no calculation, not zero exposure. Recalculation replaces rows for that
run only; failure rolls back both deletion and insertion.

Impacts reference `(edge_id, network_release_id, graph_version)`, matching the
migrated W4 road primary key. Stored full lengths and distances are calculation
snapshots. Changing source geometries requires explicit recalculation. Versions
are caller-supplied labels, not an automatic content hash or immutable history.
Concurrent edits to source datasets are outside this contract: use stable releases.
The migration's downgrade removes W6 results; back them up before a real rollback.

No inference of closure, freight loss, temporal overlap or unique physical-road
length is made. Callers select temporally compatible inputs. Real-data end-to-end
acceptance with providers remains a separate team check.

## API and frontend

`GET /api/v1/impacts?limit=100` returns up to 200 newest saved run summaries.
Each record includes string IDs, event, graph/release, impact version, method,
radius, timestamp, event provenance, affected edge count and full length.
Empty list means no saved runs. A record with count zero means a completed empty
calculation. Reads use `DATABASE_URL`; unavailable DB returns 503 without fixture
fallback. The list is bounded and is not an export of every calculation or edge.

Install project backend/db dependencies in your environment, then from repo root:

```sh
# Configure DATABASE_URL for a team/test DB managed by Alembic first.
alembic upgrade head
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

In another terminal:

```sh
cd frontend
VITE_IMPACTS_URL=http://127.0.0.1:8000/api/v1/impacts npm run build
cd ..
python3 scripts/serve_w6_panel.py --port 8766
```

Open http://127.0.0.1:8766/impacts.html. The dashboard links to the same built
page. Build config contains only a public API URL, never database credentials.
Without an override it uses `${VITE_API_URL}/impacts`. Refresh rereads saved runs;
it does not compute spatial effects. The development static server has configurable
host/port and contains no database credentials or platform-specific PostgreSQL path.

## Verification

- `database/tests/migrated_impacts.sql`: synthetic PostGIS fixtures, both methods,
  repeated refresh, overlapping event geometry, graph isolation for reused edge IDs,
  rollback on failure, stale-row removal and completed zero result. Ends in ROLLBACK.
- `backend/tests/test_impacts_db.py`: reads those results using the actual repository
  query and validates the API response schema (requires a disposable migrated DB).
- `backend/tests/test_impacts.py`: HTTP response, bounded limit, empty/zero states,
  unavailable DB and no fixture fallback.
- CI includes migrated W6 SQL, downgrade to W5, absence check, upgrade and repeat.

## Historical local teaching fixture

`w6_learning_demo.sql`, `w6_save_impacts.sql`, `w6_save_both_methods.sql` and
`check_w6_saved.sql` belong to the old manually created `freight_w6` schema.
They are not installers for the migrated schema. The old HTML is retained as
`impacts-learning.html` for reference and is not included in the build.
Do not run Alembic over that manually initialized database. Use a separate DB
for the new integration. The permanent learning DB has not been modified.

# Freight exposure v1 (participant 1, W7)

Depends on W3 freight definitions, W4 graph snapshots and W6 saved impact runs.
Review: participant 3 (DB/API) and participant 2 (routing/frontend).

GET /api/v1/exposure/options returns `freight_periods` (release ID, provenance_kind,
period_start, period_end) and `assignment_versions` (network release, graph version,
assignment version). GET /api/v1/impacts supplies saved runs and hazard provenance.

GET /api/v1/exposure?run_id=...&freight_release_id=...&assignment_version=...&period_start=YYYY-MM-DD&period_end=YYYY-MM-DD

Required exact context: saved W6 run, freight release, exact freight record period
[start,end), assignment version within that run's graph. IDs are canonical positive
int64 strings in JSON. Response: run_id, freight_release_id, assignment_version,
period_start, period_end, temporal_overlap (boolean), commodities (array).
Each commodity: commodity_id, commodity, total_flows, assigned_flows, exposed_flows,
total_tonnage, exposed_tonnage. Counts and tonnes are nonnegative; exposed <= assigned
<= total. Unknown/unreachable/unresolved OD routes remain in total but not assigned.
Repeated impacted edges never duplicate a flow. Only mode code `road` is counted.

503: DB missing/unavailable, never synthetic fallback. 404: unknown run, release or
assignment version for that graph. 422: malformed parameters or invalid period.
Empty commodities means no matching road flows, not zero observed disruption.
No date overlap returns temporal_overlap=false; UI must not describe this as event-time exposure.
Freight volumes are the full selected reporting period, not observed losses or an
estimate prorated to event duration. Money is omitted to avoid mixing currencies/price bases.

The materialized view is partitioned by graph, assignment version, freight release,
exact period and commodity. Refresh after successful route/freight ingestion.
The live exposure endpoint does not depend on the materialized-view refresh state.

W7 review addendum: migration 202610220001 seals a graph snapshot on its first
assignment. Nodes, edges and connectors then reject INSERT/UPDATE/DELETE for that
snapshot. Assignments and route edges are append-only: a path must be inserted in
the assignment creation transaction. A different path requires a new assignment
version. Legacy assignments are sealed by the migration. TRUNCATE is rejected;
owner-level trigger disabling/DDL is outside the application integrity boundary.

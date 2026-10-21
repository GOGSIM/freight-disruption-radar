Closes #20

Freight exposure previously stopped at affected roads. This change stores baseline OD routes and reports which freight flows and commodities use those roads. Two 100 t / 50 t flows crossing two affected edges now contribute 150 t once, rather than 300 t.

Builds on W3 freight reference SQL, W4 graph migration (#6/#8), W5 hazards (#17), W6 saved impacts (#16), and the C++ binding from #13. The previously reference-only freight tables are added to Alembic before the new analytics objects.

- Snapshot-aware route tables, deferred path checks and versioned C++ baseline assignment CLI.
- Deduplicated Hazard → Edge → Route → Freight → Commodity SQL and edge freight-load materialized view.
- Explicit release/period/version API and commodity charts showing missing route coverage; no fixture fallback on DB failure.
- Reversible migration, SQL/API/frontend/native integration tests and CI rollback checks.

Validation: 47 frontend tests and build; 71 backend/ETL tests passed (10 environment-dependent skips); 6 W2/W6 DB tests; native C++ → DB → exposure integration; W7 SQL assertions; downgrade to W6 and re-upgrade. Browser verified on synthetic data: 150 t from two flows over two impacted edges, without double counting.

Review: GOGSIM (participant 3, DB/API/ETL) and Konsave1 (participant 2, C++ contract/frontend). See database/docs/week-7-od-routes.md for previous-practice references and setup.

This is participant 1's slice. Real-data team acceptance and ML-driven shortest/safe integration with #19/#15 are still separate gates. Freight amounts describe the full reporting period, not observed loss. Apply migrations to an Alembic-managed DB, not a manually assembled learning schema.

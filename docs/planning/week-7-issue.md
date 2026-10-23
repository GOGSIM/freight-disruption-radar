Implement participant 1's Week 7 slice on top of Week 6 (#16), Week 5 (#17), Week 4 (#8/#6), and the W3 freight reference design.

- Promote the previously reference-only freight tables into the Alembic chain.
- Store versioned OD assignments and ordered, snapshot-aware route edges.
- Reuse the existing C++ shortest-path binding to assign baseline OD routes.
- Calculate Hazard → Edge → OD Route → Freight → Commodity exposure without duplicating flows.
- Add mv_edge_freight_load, an explicit-context API, and commodity charts with route coverage.
- Verify migration rollback, constraints, version isolation, API failure states and native integration.

Review required: participant 3 for DB/API and participant 2 for routing boundary/frontend. The separate risk-aware router work in #19 is not part of this change.

# Week 0 Start Issues

These are the first post-bootstrap issues and branch names for the three owners.

## №1 — Database & Data Visualization

Title:

```text
feat(db): define ER v0 and data-quality rules
```

Branch:

```text
feat/db-er-v0
```

Scope:

- finalize `meta/core/analytics/ml` boundaries;
- define ER v0 for sources, releases, countries, regions, commodities, and modes;
- document FK, constraint, and data-quality rules;
- prepare `docs/er/er-v0.*`;
- outline the first map/analytics wireframe.

## №2 — C++ Routing & Routing UI

Title:

```text
[ROUTER] Implement graph core and toy Dijkstra
```

Branch:

```text
feat/router-graph-core
```

Scope:

- extend the C++ graph skeleton with `Node`, `Edge`, and adjacency storage;
- implement Dijkstra on a toy graph;
- add smoke tests for connected, disconnected, and source-equals-target cases;
- align `GraphSnapshot` and `RouteResult` contracts with №3;
- outline the Route Planner shell.

The issue and branch are prepared during Week 0. Algorithm implementation
starts only after the Bootstrap Gate is complete.

## №3 — Python Backend, ETL & ML

Title:

```text
feat(python): add FastAPI health and provider foundations
```

Branch:

```text
feat/python-foundation
```

Scope:

- make FastAPI `/health/live` runnable from the backend package;
- add provider base interfaces for ETL;
- define the first source manifest structure;
- formalize the `high_impact_proxy` target stub in `docs/ml/target-definition.md`;
- prepare initial OpenAPI/Pydantic response models for frontend mocks.


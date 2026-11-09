# Week 9 — participant №2

Tracking: #32. Base: main `df209e0`. Scope: the three README Week 9 participant 2 requirements.

| Requirement | Implementation | Evidence |
|---|---|---|
| Remove US assumptions | Existing global WGS84/metre algorithms retained; arbitrary identity/coordinates exercised | `source_agnostic_test.cpp`: global geography, signed IDs, directed paths, Dijkstra/A* |
| Arbitrary graph/data pack | Explicit empty registry; pack/snapshot identity check; registry-owned manifests feed catalog; generic base-risk version | `test_week9_router_boundary.py`: new pack through catalog/roads/REST, with and without DB catalog, eager/lazy |
| Graph version metadata | Owned optional GraphMetadata and read-only pybind properties; native identity validated before caching | C++ lifetime and native Python buffer/identity regressions, invalid binding/identity tests |

The native loader already had no FAF-specific columns or US coordinate bounds.
No geographic algorithm rewrite is needed. The added metadata is copied, never a
retained string_view. Manually built graphs have no invented metadata. Search
signatures, RouteResult, REST shapes and frozen OpenAPI are unchanged.

`graph-base-risk-v1` describes base-risk metrics for an otherwise unspecified pack,
not a learned model. Existing named risk versions and inference model identity
are preserved. Shortest-only requests still return an unavailable safest variant.
An unavailable/old binding retains 503; read-only startup and lazy loading remain.

Local baseline: 159 Python passed / 70 skipped, 81 frontend passed, 46 CTest passed.
After implementation: 48 Release CTest passed; Python/native and compatibility
results are recorded on the PR at the tested head. DB/ML extras are unavailable
locally; their skips are not evidence of integration success. Native Python build
uses the same CPython 3.12 ABI and MinGW runtime as the local baseline. The CI
native-enabled job explicitly executes the new boundary suite.

Week 10 is a separate dependent branch because both weeks were explicitly requested
in one implementation task. No main merge is performed. Its PR must be retargeted
after Week 9 is approved and squash-merged; no duplicate W9 changes should be reviewed
as W10. Plans remain reference documents; actual results take precedence over estimates.

Review corrections: `road_geometry_source` in a manifest selects `file` (default)
or `postgis` for that pack in `ROUTING_GEOMETRY_SOURCE=auto`. The existing Houston
manifest opts into PostGIS, preserving its configured-DB behavior. New file packs
do not query an unrelated DB just because DATABASE_URL is configured. Explicit
global `file`/`postgis` modes retain their override behavior (and the dev-mini
fixture keeps its existing file geometry). A selected PostGIS snapshot must still
be complete and return the exact ordered route edges; failures do not fall back.

Readiness now checks every registered native graph and uses its own first node
for a same-node search, including signed/zero IDs and lazy loading. Empty registries,
missing bindings/methods and failed searches remain unavailable. Existing DB,
model-artifact and feature-source readiness requirements are unchanged. Regressions
exercise a custom-only registry and real native REST with DATABASE_URL configured;
CI installs psycopg in the native job so the auto-source regression is exercised.

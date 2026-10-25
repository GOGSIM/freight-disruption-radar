# Week 8 — participant 2: Router API stabilization

Scope: the four participant 2 requirements in README, not all participants' MVP
tasks. Base: main `1ce6c0e` after PRs #19 and #21. Tracking: issue #24.
Branch: `konash/week-8-participant-2-router-stabilization`.

## Acceptance map

| README requirement | Implementation / verification |
|---|---|
| Stabilize Router API | Existing C++/pybind signatures and RouteResult fields remain unchanged; numeric regression tests and native boundary checks |
| Invalid/unreachable behavior | Explicit empty native failure results, strict IDs/overlay/lambda, same-node zero geometry, REST boundary regression matrix |
| Performance sanity | Configurable synthetic benchmark: correctness gate, Dijkstra/A*/risk-aware, median/p95 and expanded nodes; recorded optimized-build environment |
| Scenario UI skeleton | `scenarios.html`: validated in-memory draft, fixed baseline context, reset/error/retry states, explicit unsupported simulation; no fabricated routing or persistence |

## Stable boundary

`RouterGraph.shortest_path`, `astar_path`, `shortest_path_with_risk`,
`risk_aware_path`, and the legacy snapshot functions retain their arguments.
Successful native results retain ordered signed-int64 IDs, physical distance,
weighted/max risk and expanded node count. Failure results retain an explicit
`invalid_source`, `invalid_target` or `unreachable` status, empty nodes/edges and
null metrics. Same-node results retain one node, no edges, zero metrics; REST
geometry is null. No alternate Python path-search implementation is introduced.

Invalid types, nonfinite values and out-of-range numeric inputs raise ValueError
at pybind. A failed request does not mutate the cached graph or a later overlay.
C++ Dijkstra/A* optimize physical length; risk-aware routing keeps the Week 7
objective and lambda-zero equivalence. Native tests cover signed IDs, directed
disconnection, repeated calls, zero routes and numeric extremes.

The shared REST/OpenAPI/error-envelope work belongs to participant 3, PR #22.
On current main, unreachable routes map to HTTP 422; PR #22 introduces
RouteNotFound and maps them to 404. The new HTTP regression chooses that exact
published behavior based on the adapter type present, rather than accepting
either status indiscriminately. This branch does not rewrite shared API/schema
files or create a competing OpenAPI snapshot. Invalid request 422, unknown pack
404 and unavailable dependency 503 remain explicit.

## Scenario workspace

Build frontend and open `scenarios.html` from the route-planner link, the freight
exposure page, or directly. The exposure navigation also remains discoverable
from PR #23's new default MVP page, even when the old dashboard becomes demo.html.
The configuration reuses the validated baseline `routeRequest`. The UI displays
data pack, hazard, impact/model identity and baseline lambda. A user can validate
a named lambda draft and reset it. The draft is memory-only and is never sent
to routes/scenario endpoints. Reload discards it. No route, exposure, saved
scenario or model result is invented. Actual scenario execution is future work,
explicitly outside the Week 8 skeleton requirement.

## Other participants and limits

PR #22 head `9199c0b`: PostgreSQL feature source, safe errors/OpenAPI freeze and
Compose orchestration. PR #23 head `fc6d3ef`: DB integrity, final MVP analytics
and map. Neither is merged into this delivery branch. Integration checks use
temporary combined snapshots, preserving authorship and a participant-2-only diff.
Scenario navigation is inside the existing route-planner panel so PR #23 can
rename the legacy dashboard to `demo.html` and keep its own MVP entrypoint.

No migrations, DB/ML implementation, alternate MVP page, Docker orchestration,
raw data or model artifact is added. A synthetic benchmark is performance
sanity, not an SLA or evidence of the team's real-data MVP DoD. Docker clean-start
and real-data acceptance remain the integration gates owned by participants 1/3.

## Verification

Run the normal frontend tests/build and Python/native checks. Native benchmark
instructions, actual measurements and compatibility snapshot results are recorded
in `docs/benchmarks/week-8-router.md`. Required reviews: participants 1 and 3.

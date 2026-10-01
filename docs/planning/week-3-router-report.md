# Week 3 — Route Contract and Planner Report

Branch: `feat/router-route-contract`.

Owner: participant №2, C++ Routing & Frontend.

## Completed

- Published `contracts/route-result-v0.md` as the single shortest-path boundary.
- Replaced ambiguous `std::optional<Route>` with typed `RouteResult` statuses:
  `ok`, `invalid_source`, `invalid_target`, and `unreachable`.
- Defined failure invariants: empty node/edge lists and `nullopt` distance.
- Kept `source == target` valid: one node, no edges, distance `0.0`.
- Fixed deterministic v0 tie-break behavior and sorted adjacency by `EdgeId`.
- Verified both directions of the versioned `dev-mini` graph fixture.
- Published `contracts/zone-connector-v0.md` with threshold, graph identity,
  unresolved reasons, deterministic nearest-node choice and ownership boundary.
- Added versioned request and C++ result JSON examples.
- Reworked the Route Planner shell to use `zone-west` / `zone-east`, coordinate
  requests, the shared `route-comparison.json` fixture and response validation.
- Updated the dashboard request so it already sends the Week 3 coordinate shape.

## Public routing behavior

| Input | Status | Nodes/edges | Distance |
|---|---|---|---|
| valid reachable endpoints | `ok` | ordered | finite value |
| same valid endpoint | `ok` | one node / no edges | `0.0` |
| missing source | `invalid_source` | empty | null |
| missing target | `invalid_target` | empty | null |
| disconnected target | `unreachable` | empty | null |

The Python binding must map these statuses without collapsing invalid endpoints
into `unreachable`. Geometry remains an order-preserving Python lookup by the
returned `edge_ids`.

## Connector hand-off

Participant №3 resolves a zone or coordinate against one immutable
`network_release_id` / `graph_version`. An unresolved connector prevents the C++
call. C++ receives only resolved int64 `NodeId` values; it never chooses nearest
nodes or reads zone geometry.

## Verification

```text
C++20 strict compile       passed (-Wall -Wextra -Wpedantic)
Catch2                     23/23 test cases, 91 assertions passed
Frontend syntax checks     passed
Frontend unit tests        8/8 passed
Frontend production build  passed
JSON fixtures              parsed by build/tests
```

The local CMake cache still references a removed Ninja executable, so the C++
suite was linked directly with MinGW GCC 15.2 and the repository's cached Catch2
libraries. CI continues to exercise the normal CMake/CTest path.

## Week 3 DoD — participant №2

```text
[x] route data contract frozen
[x] zone-to-road connector requirements documented
[x] public RouteResult contract implemented and tested
[x] deterministic tie-break documented and tested
[x] dev-mini forward/reverse fixtures tested
[x] Route Planner shell consumes a versioned mock response
[x] frontend request matches the documented coordinate shape
[x] invalid, unreachable and source=target behavior is explicit
```

## Deliberately deferred

- pybind11 implementation belongs to participant №3 integration work;
- real OSM graph loading belongs to Week 4;
- risk-aware routing and safe-route calculation belong to later weeks;
- the shell remains inside the current shared static frontend foundation until
  the team introduces the planned React/Vite foundation in one shared change.

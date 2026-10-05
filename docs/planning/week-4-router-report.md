# Week 4 — Road Routing and Geometry Report

Branch: `feat/router-week-4`.

Owner: participant №2, C++ Routing & Frontend.

## Completed

- Kept Week 3 `RouteResult` and deterministic tie-break behavior unchanged.
- Added capacity reservation to `Graph` and to the GraphSnapshot loader so a
  regional batch does not repeatedly rehash the node, edge and adjacency maps.
- Added a road-graph acceptance suite that enters through `GraphSnapshot` and
  verifies sparse int64 road IDs, ordered `EdgeId` output, accumulated distance,
  one-way behavior and a disconnected component.
- Made the Route Planner accept the Week 4 shortest-only REST shape where
  `safest.status` is `unavailable` with null metrics.
- Stopped the frontend from rendering unavailable route metrics as false zeroes.
- Added an SVG geometry preview generated only from the ordered API GeoJSON
  `LineString`; the browser does not invent or reorder road geometry.
- Added response validation before the live dashboard renders route metrics.
- Serialized REST `edge_ids` as canonical int64 decimal strings so browser code
  preserves database/C++ identifiers outside JavaScript's safe integer range.
- Kept the mock route preview independent from API data refreshes, preventing a
  stale caption and selection from being paired with a different geometry.
- Replaced variadic `Math.min`/`Math.max` geometry bounds with an iterative scan
  that handles regional LineStrings with hundreds of thousands of coordinates.

## Verification

```text
C++20 strict compile       passed (-Wall -Wextra -Wpedantic)
Catch2                     26/26 test cases, 105 assertions passed
Frontend syntax checks     passed
Frontend unit tests        14/14 passed
Frontend production build  passed
Backend contract tests     3/3 passed
Whitespace check           passed
```

The local CMake cache still points to the unavailable Ninja executable. The C++
suite was therefore linked directly with MinGW GCC and the existing Catch2
artifacts, using the same sources and strict warning flags as the CMake target.

## Week 4 DoD — participant №2

```text
[x] GraphSnapshot routes through the production GraphLoader and Dijkstra
[x] sparse int64 NodeId / EdgeId values remain stable
[x] one-way roads are traversed only in their stored direction
[x] unreachable routes return the typed empty result
[x] ordered edge sequence and total distance are verified
[x] frontend accepts the shortest-only Week 4 response
[x] frontend renders returned route geometry without recomputing it
[x] REST edge IDs preserve the full signed int64 range as decimal strings
[x] refresh and mock preview geometry remain independent and consistent
[x] large route geometry bounds are computed without variadic argument limits
[x] graph loader reserves capacity once for regional snapshots
```

## Team integration still required

The repository still has no committed real regional OSM snapshot. The road
acceptance fixture in this branch is intentionally synthetic and is not claimed
as the critical Week 4 checkpoint. Closing the team DoD still requires:

1. participant №3 to provide a real OSM-preprocessed GraphSnapshot and a working
   pybind11/FastAPI runtime;
2. participant №1's MapLibre road/route layer to consume the same graph version;
3. a browser test proving browser → FastAPI → pybind11 → C++ → OSM → geometry.

Until those inputs are integrated, the participant №2 implementation is ready
for the vertical slice, but the project-wide Week 4 `real OSM graph` checkpoint
remains open.

# Week 5–6 — Routing and Route Comparison report

Branch: `codex/router-weeks-4-6`.

Owner: participant №2, C++ Routing & Frontend.

## Week 4 integration fix

The participant №2 contract serializes REST `edge_ids` as canonical signed
int64 strings. The integrated Week 4 Python adapter still emitted JSON numbers,
so the combined Pydantic/frontend contract tests disagreed and large IDs could
lose precision in JavaScript. The adapter, schema, fixtures and tests now use
one string boundary while pybind keeps native Python integers.

## Week 5

- Added immutable `RiskField` overrides with `Edge.base_risk` fallback.
- Added distance-weighted and maximum active-edge risk to `RouteResult`.
- Published the v1 C++/Python/REST metrics contract.
- Added a mock shortest-versus-safer UI comparison with distance/risk deltas
  and separate geometry styling.

Risk affects metrics only in Week 5. The Week 7 cost formula is intentionally
not introduced early.

## Week 6

- Added A* to the public C++ API and pybind module.
- Preserved correctness with a scaled Haversine heuristic that remains
  admissible for simplified snapshots.
- Added A*=Dijkstra optimum, endpoint, unreachable and synthetic-distance
  tests.
- Added `expanded_nodes` diagnostics and a standalone Dijkstra/A* benchmark
  harness.

## Commands

```text
cmake -S cpp-router -B build/cpp-router
cmake --build build/cpp-router --parallel
ctest --test-dir build/cpp-router --output-on-failure
build/cpp-router/freight_router_benchmark

python -m pytest -q
npm test -- --run
npm run build
```

## Verification

```text
CMake/C++ tests          32/32 passed, 130 assertions
pybind import check      passed (Dijkstra + A*)
Python tests             32 passed, 5 skipped, 9 subtests passed
Frontend tests           35/35 passed
Frontend typecheck/build passed
```

Local benchmark fixture (80-node corridor with 1,600 dead-end branch nodes):

```text
Dijkstra median 864.8 us, P95 2062.3 us, 1428 expanded nodes
A*       median  79.0 us, P95  186.0 us,  117 expanded nodes
```

Timings are machine-specific and are recorded only as a harness sanity check;
the correctness tests, not these values, are the regression boundary.

# Week 8 router verification and performance sanity

Participant 2, 2026-10-25. No timing SLA is implied.

## Reproduce

Configure an optimized build, not a Debug pybind build:

```sh
cmake -S cpp-router -B build/router-release -DCMAKE_BUILD_TYPE=Release -DFREIGHT_ROUTER_BUILD_PYTHON_MODULE=OFF
cmake --build build/router-release --config Release --parallel 2
ctest --test-dir build/router-release -C Release --output-on-failure
build/router-release/freight_router_benchmark --corridor 80 --branches 20 --iterations 100 --warmup 5 --risk-lambda 2
build/router-release/freight_router_benchmark --corridor 400 --branches 20 --iterations 100 --warmup 5 --risk-lambda 2
build/router-release/freight_router_benchmark --corridor 1000 --branches 40 --iterations 30 --warmup 3 --risk-lambda 2
```

On Windows the binary has `.exe`; multi-config generators put it in `Release/`.
Use the compiler/runtime PATH configured for the build. Catch2 is installed or
fetched by the existing CMake configuration; pybind is not needed for this run.
`--help` lists options. Invalid/excessive sizes, invalid lambda or zero iterations
fail with exit 2. CI checks correctness and rejection, not a machine-specific
latency or speedup threshold. Benchmark tests have 30-second timeouts.

The deterministic `synthetic-two-corridors-v1` graph has one short risky corridor,
one longer low-risk corridor and directed dead-end branches. A sparse overlay
changes the short corridor to 0.9 risk; other edges use immutable base risk.
No external data/model or I/O is timed. Graph/overlay construction happens once;
each sample searches that loaded graph. Reported time includes native search,
path reconstruction and metrics, but excludes the independent result checks.

Before timing, a separate path/metric verifier checks directed connectivity and
recomputed distance/risk. An analytical two-corridor objective oracle verifies
the optimum. A*=Dijkstra and lambda-zero equality are checked; every warmup and
sample must reproduce its expected result. Expanded-node count is diagnostic.

## Measured optimized build

Windows x64, AMD Ryzen 5 5600 (6 cores/12 logical), MSYS2 GCC 16.1.0,
CMake Release (`NDEBUG`), single-process sequential algorithm runs. Background
desktop load is not controlled. Numbers are microseconds, not milliseconds.
Measurements are local observations, not portable performance guarantees.

| Nodes / edges | Samples / warmup | Algorithm | Median us | p95 us | Expanded nodes |
|---|---|---|---:|---:|---:|
| 1,760 / 1,760 | 100 / 5 | Dijkstra | 519.8 | 557.8 | 1,501 |
| 1,760 / 1,760 | 100 / 5 | A* | 57.3 | 60.3 | 117 |
| 1,760 / 1,760 | 100 / 5 | Risk-aware | 215.3 | 228.7 | 723 |
| 8,800 / 8,800 | 100 / 5 | Dijkstra | 3,368.15 | 3,874.8 | 8,526 |
| 8,800 / 8,800 | 100 / 5 | A* | 1,284.3 | 1,330.3 | 2,192 |
| 8,800 / 8,800 | 100 / 5 | Risk-aware | 1,122.85 | 1,340.5 | 3,815 |
| 42,000 / 42,000 | 30 / 3 | Dijkstra | 17,127.35 | 25,675.1 | 40,985 |
| 42,000 / 42,000 | 30 / 3 | A* | 7,248.15 | 7,484.8 | 12,630 |
| 42,000 / 42,000 | 30 / 3 | Risk-aware | 6,246.1 | 6,533.8 | 17,612 |

For the three sizes, Dijkstra/A* distances are 7,900 / 39,900 / 99,900 m,
weighted risk approximately 0.9. Risk-aware distances are
8,895 / 42,495 / 105,495 m, weighted risk approximately 0.05. Lambda is 2.
Risk-aware optimizes a different cost, so its latency is not an A* speedup claim.
This fixture favors geometric pruning; no conclusion about arbitrary graphs,
real-data route latency, service throughput or Python/REST overhead follows.

## Integration compatibility gates

Base main: `1ce6c0e`. Other participants' exact reviewed heads:

- #22: `9199c0bd5b9aaaaae9552faeb9cd9279a328ca88`.
- #23: `fc6d3ef4c84efc1f2079bc11991c9a002f941214`.

Read-only `git merge-tree` is used for each combination. Tests run from exported
temporary combined trees rather than merging their work into this branch.
Our native module is rebuilt from the current source for the Python runs.

**Historical cross-PR gate (2026-10-25):** combining the exact #22/#23 heads above without this branch already
fails `test_openapi_v1_matches_generated_snapshot`: #23 adds `/api/v1/mvp` and
its schema while #22 freezes a snapshot without them. This is independently
reproduced on tree `9993151cb978ab1aab33c3ae679cceca24f82d0b` (1 failed,
3 passed for OpenAPI/MVP tests). The owning participants must reconcile the
freeze after integrating their APIs. This branch deliberately does not rewrite
their OpenAPI or migration files. Do not describe the whole three-party merge
as unconditionally green while that upstream gate is unresolved.

## Executed verification matrix

All combinations merged without text conflicts. The module was rebuilt after
the native changes. All Python runs also passed 44 subtests; skips are explicit
local DB/artifact/ML-extra requirements, not passed DB/Compose checks.

| Exported combination | Frontend | Python passed / skipped | Additional failure |
|---|---:|---:|---|
| Our branch on main | 72 / 72 | 126 / 48 | none |
| Our branch + #22 | 72 / 72 | 146 / 50 | none; frozen OpenAPI passes |
| Our branch + #23 | 76 / 76 | 129 / 63 | none |
| Our branch + #22 + #23 | 76 / 76 | 148 / 65 | existing OpenAPI snapshot mismatch described above |

Frontend builds passed in every exported combination. Scenario navigation from
the final MVP remains available via its freight exposure link, avoiding reliance
on the legacy dashboard filename. Native Release CTest: **46/46** (43 Catch2
cases plus three benchmark sanity/invalid-input gates). Extended pybind import
check passed, including the existing strict NumPy scalar matrix. No local Docker
engine or migrated disposable PostgreSQL was available for a new DB clean-start;
those are not claimed as local results. Existing upstream CI is not a substitute
for combined-schema freeze reconciliation.

## Review recheck on current main (2026-10-30)

The branch now includes main `7102b87`, where the reviewed #22/#23 integration
and updated OpenAPI snapshot have landed. The cross-PR snapshot mismatch above
describes the original heads, not a current unresolved blocker. No frozen schema
or API is changed by our review fix.

Scenario lifecycle tests now exercise the actual module entrypoint through
repeated persisted pagehide/pageshow cycles and final teardown, with ready drafts
and pending configuration. Cached pages preserve their controller; a real final
exit still aborts requests and prevents late responses from restoring controls.
The page explains that a cached draft is memory-only, not persistently saved.

The full Windows Python run additionally exposed a portable-test issue already
present on main: the MVP contract test used the system cp1251 decoder for a UTF-8
JSON file containing Cyrillic text. Explicit UTF-8 matches the generated schema;
only the test's encoding is corrected, not the artifact or production model.

Follow-up verification: frontend 81/81 plus production build, native Release
CTest 46/46 and extended pybind checks pass. Python: 151 passed, 70 skipped,
44 subtests passed; skips still require local DB/ML/artifact dependencies.
Read-only merge checks against Week 9 heads `943ae86` (participant 1) and
`38f33c5` (participant 3) are text-conflict-free. Our packaging test was moved
within its existing file, unchanged, to avoid competing EOF insertions with the
data-pack test. This is not a claim of complete Week 9 functional acceptance.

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
| 1,760 / 1,760 | 100 / 5 | Dijkstra | 503.3 | 541.0 | 1,501 |
| 1,760 / 1,760 | 100 / 5 | A* | 56.9 | 74.8 | 117 |
| 1,760 / 1,760 | 100 / 5 | Risk-aware | 221.2 | 275.2 | 723 |
| 8,800 / 8,800 | 100 / 5 | Dijkstra | 3,750.7 | 5,708.7 | 8,526 |
| 8,800 / 8,800 | 100 / 5 | A* | 1,400.7 | 1,674.1 | 2,192 |
| 8,800 / 8,800 | 100 / 5 | Risk-aware | 1,271.5 | 2,021.3 | 3,815 |
| 42,000 / 42,000 | 30 / 3 | Dijkstra | 24,954.3 | 31,116.6 | 40,985 |
| 42,000 / 42,000 | 30 / 3 | A* | 9,215.7 | 10,791.6 | 12,630 |
| 42,000 / 42,000 | 30 / 3 | Risk-aware | 6,748.2 | 7,900.5 | 17,612 |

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

**Existing cross-PR gate:** combining #22 and #23 without this branch already
fails `test_openapi_v1_matches_generated_snapshot`: #23 adds `/api/v1/mvp` and
its schema while #22 freezes a snapshot without them. This is independently
reproduced on tree `9993151cb978ab1aab33c3ae679cceca24f82d0b` (1 failed,
3 passed for OpenAPI/MVP tests). The owning participants must reconcile the
freeze after integrating their APIs. This branch deliberately does not rewrite
their OpenAPI or migration files. Do not describe the whole three-party merge
as unconditionally green while that upstream gate is unresolved.

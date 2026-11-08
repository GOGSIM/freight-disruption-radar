# Week 10 EU router performance smoke

Measured 8 November 2026, Windows x64, AMD Ryzen 5 5600, GCC 16.1, CMake Release,
CPython 3.12 / pybind11 3.1.0. 30 samples after 3 warmup calls for each algorithm.
Times include pybind call/result conversion and native search; physical-path and
restriction validation happens outside the timed interval. These are desktop
measurements, not an SLA or isolated native C++ microseconds.

Graph `eu-osm-corridor-20261108-56f41ba47f7c-v1`: 77262 nodes / 84654 directed edges.
Initial file parsing + validation + native construction: 3312.5 ms.
Largest strongly connected component for endpoint selection: 44256 states.
Each endpoint is <=509 m from its documented approach point. No country centroid
or invented connector was used. All six paths passed directed-chain/geometry,
physical distance, Dijkstra/A* equality and 4363 source restriction checks.

| Origin → destination | Distance km | Dijkstra median/p95 ms | A* median/p95 ms | Expanded Dijkstra/A* |
|---|---:|---:|---:|---:|
| rotterdam → ruhr-duisburg | 219.309 | 12.319 / 13.760 | 8.217 / 8.910 | 16832 / 7550 |
| rotterdam → frankfurt-am-main | 456.831 | 42.623 / 50.796 | 32.761 / 36.952 | 55209 / 33193 |
| ruhr-duisburg → rotterdam | 214.156 | 27.556 / 29.347 | 7.385 / 8.015 | 39273 / 6977 |
| ruhr-duisburg → frankfurt-am-main | 251.882 | 36.279 / 38.930 | 15.340 / 16.867 | 48861 / 14983 |
| frankfurt-am-main → rotterdam | 461.678 | 40.327 / 44.441 | 33.913 / 36.230 | 56454 / 35671 |
| frankfurt-am-main → ruhr-duisburg | 253.406 | 18.191 / 19.865 | 9.546 / 10.514 | 25579 / 9235 |

Rotterdam→Ruhr→Frankfurt is two explicit legs; the unconstrained direct path is
checked separately and is not assumed to visit Ruhr. Memory was not measured.
The local pybind Release build disables only symbol stripping because MinGW strip
cannot handle this checkout's Unicode path; optimized C++ compilation remains on.

Reproduce with `scripts/materialize_eu_graph.py` and `scripts/verify_eu_routes.py`
using the commands in the release README. CI checks correctness and finite results,
not a machine-dependent millisecond threshold. The small offline sample has a
separate version and is not this full-corridor performance experiment.


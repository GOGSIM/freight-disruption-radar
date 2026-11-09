# Week 10 EU router performance smoke

Measured 8 November 2026, Windows x64, AMD Ryzen 5 5600, GCC 16.1, CMake Release,
CPython 3.12 / pybind11 3.1.0. 30 samples after 3 warmup calls for each algorithm.
Times include pybind call/result conversion and native search; physical-path and
restriction validation happens outside the timed interval. These are desktop
measurements, not an SLA or isolated native C++ microseconds.

Graph `eu-osm-corridor-20261108-56f41ba47f7c-v2`: 148844 states / 162787 directed edges.
Initial file parsing + metadata validation + native construction: 10534.1 ms.
Coordinate selection uses the same physical-node resolver as REST, a neutral
origin and every arrival state of the destination. Each endpoint is <=509 m
from its documented approach point. No country centroid
or invented connector was used. All six paths passed directed-chain/geometry,
physical distance, Dijkstra/A* equality and 4363 source restriction checks.

| Origin → destination | Distance km | Dijkstra median/p95 ms | A* median/p95 ms | Expanded Dijkstra/A* |
|---|---:|---:|---:|---:|
| rotterdam → ruhr-duisburg | 219.309 | 24.495 / 34.383 | 16.867 / 24.923 | 16842 / 7561 |
| rotterdam → frankfurt-am-main | 456.831 | 134.668 / 158.739 | 77.776 / 87.404 | 55472 / 33354 |
| ruhr-duisburg → rotterdam | 214.156 | 69.453 / 79.187 | 12.144 / 13.253 | 39499 / 6988 |
| ruhr-duisburg → frankfurt-am-main | 251.882 | 105.919 / 113.421 | 27.579 / 30.579 | 49094 / 15024 |
| frankfurt-am-main → rotterdam | 461.678 | 124.577 / 133.755 | 83.380 / 121.114 | 56717 / 35891 |
| frankfurt-am-main → ruhr-duisburg | 253.406 | 56.851 / 102.486 | 18.660 / 22.792 | 25685 / 9266 |

Rotterdam→Ruhr→Frankfurt is two explicit legs; the unconstrained direct path is
checked separately and is not assumed to visit Ruhr. Memory was not measured.
The local pybind Release build disables only symbol stripping because MinGW strip
cannot handle this checkout's Unicode path; optimized C++ compilation remains on.

Frankfurt uses the explicit retained-road approach (50.1284144, 8.5905859).
The earlier approximate point (50.128, 8.596) selects a different, disconnected
component under ordinary nearest-physical-node selection; a REST regression checks
404 for that request. The resolver does not silently choose a farther component.
All six documented requests pass the independent relation-geometry audit.

Reproduce with `scripts/materialize_eu_graph.py` and `scripts/verify_eu_routes.py`
using the commands in the release README. CI checks correctness and finite results,
not a machine-dependent millisecond threshold. The small offline sample has a
separate version and is not this full-corridor performance experiment.

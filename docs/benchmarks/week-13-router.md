# W13: Dijkstra / A* performance and process memory

Measured 10 November 2026 (Europe/Moscow), code `232d0d3`, clean tracked tree.
Windows x64, GCC Release, 30 samples after 3 warmups per case. Two experiments reverse algorithm launch order. No concurrent test/build workload was run during measurements.

## Scope and reproducibility

Before = existing Dijkstra strategy; after = existing A* strategy on identical inputs. This is an algorithm-choice comparison, not a claimed code-revision speedup or a production default change. Native search/adjacency representation is unchanged.

Graph: 148,844 states / 162,787 directed transitions, `eu-osm-corridor-20261108-56f41ba47f7c-v2`. Full pinned release, not the 25-node offline sample. Neutral origin / every arrival state uses the existing published control definitions. All six physical optima, directed chains, native risk metrics and repeatability were verified. W10 restriction-audit evidence remains in its original report; it was not rerun as part of each W13 timing sample.

Raw measurements include all samples, dataset/native/driver SHA-256, build/compiler metadata, worker IDs, load timing and peak-memory phases:

- [Dijkstra first](results/week13-eu-dijkstra-first.json)
- [A* first](results/week13-eu-astar-first.json)
- [dev-mini control](results/week13-dev-mini.json)

## Timing and expanded nodes

Times are pybind call + native search + result conversion in milliseconds; parsing, verification, memory reads and IO are excluded. P95 is nearest-rank ceil(0.95*n). No machine-dependent CI threshold.

| Query | Dijkstra median / P95 ms | A* median / P95 ms | Expanded Dijkstra / A* |
|---|---:|---:|---:|
| rotterdam->ruhr-duisburg | 21.758 / 25.262 | 12.399 / 13.545 | 16842 / 7561 |
| rotterdam->frankfurt-am-main | 129.438 / 137.693 | 72.975 / 77.990 | 55472 / 33354 |
| ruhr-duisburg->rotterdam | 69.285 / 72.183 | 11.265 / 12.410 | 39499 / 6988 |
| ruhr-duisburg->frankfurt-am-main | 115.050 / 122.703 | 26.200 / 29.637 | 49094 / 15024 |
| frankfurt-am-main->rotterdam | 129.762 / 141.459 | 82.823 / 85.455 | 56717 / 35891 |
| frankfurt-am-main->ruhr-duisburg | 37.904 / 50.151 | 15.103 / 16.746 | 25685 / 9266 |

Across both orders A*/Dijkstra median ratio ranged 0.123–0.661; expanded-node ratio ranged 0.177–0.633. These observations support A* for these EU cases; they do not guarantee a speedup on every graph or a service SLA.

## Memory

Isolated sequential process per algorithm. Measured peak includes interpreter, NumPy, Python snapshot, validation index, native graph and returned paths. High-water differences are not live allocations or isolated native search memory. CSV loading may establish the process peak before search; do not attribute the whole value to adjacency.

| Order | Algorithm | Loaded + audit peak MiB | Post-search peak MiB | Additional high-water MiB |
|---|---|---:|---:|---:|
| dijkstra first | dijkstra | 790.94 | 790.94 | 0.00 |
| dijkstra first | astar | 790.28 | 790.28 | 0.00 |
| astar first | astar | 789.96 | 789.96 | 0.00 |
| astar first | dijkstra | 790.54 | 790.54 | 0.00 |

The near-equal process peaks do not demonstrate a meaningful memory improvement for A*. An adjacency bottleneck has not been established by these measurements; no representation rewrite is justified in this delivery. If native allocation profiling later proves one, benchmark the same versioned cases before/after that separate change. The conditional README optimization requirement is addressed by this measured decision, not by speculative core churn.

Windows uses [PSAPI PeakWorkingSetSize in bytes](https://learn.microsoft.com/en-us/windows/win32/api/psapi/ns-psapi-process_memory_counters). Linux/macOS use [resource.getrusage](https://docs.python.org/3/library/resource.html); [platform-dependent units](https://bugs.python.org/issue30513) are normalized to bytes. Values from different OS/machines are not equivalent comparative baselines.

## Reproduce

Build the native module in Release with Python/pybind11 dependencies installed; choose the actual output directory (multi-config generators place the module in Release). Performance mode checks actual compiled configuration/NDEBUG and imported module path. CI uses explicitly marked smoke mode and checks correctness/finite results, not latency/RSS thresholds.

```text
python -m scripts.materialize_eu_graph --output build/eu-full
python -m scripts.benchmark_router --native-dir build/w13-release --manifest build/eu-full/manifest.yaml --cases data/packs/eu-nl-de-be-2024/routing/control-routes.json --iterations 30 --warmup 3 --order dijkstra-first --output build/eu-dijkstra-first.json
python -m scripts.benchmark_router --native-dir build/w13-release --manifest build/eu-full/manifest.yaml --cases data/packs/eu-nl-de-be-2024/routing/control-routes.json --iterations 30 --warmup 3 --order astar-first --output build/eu-astar-first.json
```

Use the same interpreter/dependency environment as the built module. No raw graph, binary/model artifacts or generated build files are committed. Native W12 diagnostics and final ML/explanation acceptance are separate from this performance experiment.

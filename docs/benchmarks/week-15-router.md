# W15: routing benchmark tables

This delivery reuses the [W13 driver and methodology](week-13-router.md).
Fresh W15 evidence is recorded separately; historical W13 JSON is not edited.
Before means Dijkstra, after means A* on the same graph, not a code-revision
optimization or a production strategy switch.

The measured code commit is recorded in every raw JSON. A subsequent docs/evidence
commit publishes the numbers; it must not be described as the measured revision.
An optimized new native module, not an old copied PYD, supplies each worker.
Parsing/IO/validation are outside search timing, which includes pybind call,
native search and conversion. Validation of status, physical optimum, directed
chain and risk metrics runs after every sample. Equal optima need not share IDs.

Full EU v2: 148,844 states, 162,787 directed transitions, graph
`eu-osm-corridor-20261108-56f41ba47f7c-v2`; six published control directions.
Three warmups, 30 samples per query/algorithm, sequential isolated workers and
both launch orders. P95 is nearest-rank ceil(0.95*n). Dev-mini is a separate
sanity control, not a substitute for the full EU release.

Memory is Windows PeakWorkingSetSize of the whole worker: interpreter, NumPy,
snapshot, audit index, graph and results. High-water delta is neither a live
allocation measurement nor native adjacency memory. No cross-OS baseline or
machine-dependent CI threshold is introduced.

## Reproduce

First follow the [Release build](../../cpp-router/README.md) from the repository
root. Its Ninja example creates the module in `build/router`. Select that same
directory once for both the import check and every benchmark worker:

```sh
set -eu
router_native_dir="$PWD/build/router"
# For a multi-config Release build, use this instead:
# router_native_dir="$PWD/build/router/Release"
export PYTHONPATH="$router_native_dir"
uv run python -c 'import freight_router_py as native; print(native.__file__); print(native.build_metadata)'
uv run python -m scripts.materialize_eu_graph --output build/week15/eu-full
uv run python -m scripts.benchmark_router --native-dir "$router_native_dir" --manifest build/week15/eu-full/manifest.yaml --cases data/packs/eu-nl-de-be-2024/routing/control-routes.json --iterations 30 --warmup 3 --order dijkstra-first --output build/week15/eu-dijkstra-first.json
uv run python -m scripts.benchmark_router --native-dir "$router_native_dir" --manifest build/week15/eu-full/manifest.yaml --cases data/packs/eu-nl-de-be-2024/routing/control-routes.json --iterations 30 --warmup 3 --order astar-first --output build/week15/eu-astar-first.json
uv run python -m scripts.benchmark_router --native-dir "$router_native_dir" --manifest data/sample/dev-mini/manifest.yaml --cases docs/benchmarks/cases/dev-mini.json --iterations 30 --warmup 3 --order dijkstra-first --output build/week15/dev-mini.json
```

The import check must print the newly built module under `router_native_dir` and
Release/NDEBUG metadata. For a multi-config generator, build and test with
`--config Release` / `-C Release` and select `build/router/Release` above. The
historical evidence was measured in a separate `build/week15/native` directory;
that path is not a prerequisite for reproducing the method. Run from a clean code
commit without concurrent local builds/tests/training.
Raw fields include native/driver/input hashes, compiler/configuration, worker IDs,
all samples and process-memory phases. Recompute medians/P95 from those samples
before relying on a table. A smoke report is correctness evidence only.

This is W15 documentation/rehearsal; W16 final benchmark remains a separate task.

## Fresh results — 18 November 2026

Measured clean code: `6bc92389569772519a19b40ed33ec6f14143ff40`.
Windows 11 x64, Python 3.12.14, GCC 16.1.0 Release (`-O3 -DNDEBUG`).
Optional strip was disabled for the Unicode Windows workspace; search remains optimized.
UTF-8 was enabled for Git identity capture. Local dependency reuse is not a clean-clone proof.
Published raw JSON uses LF line endings; hashes below describe those exact published bytes.

### eu-dijkstra-first

[Raw samples](results/week15-eu-dijkstra-first.json), SHA-256 `72a306c0671ecdc2e9845b8ff2a685304f4b95b6989864e2ca6a898d87aa2993`.

| Query | Dijkstra median / P95 ms | A* median / P95 ms | Expanded Dijkstra / A* |
|---|---:|---:|---:|
| rotterdam->ruhr-duisburg | 13.311750 / 14.991600 | 7.446000 / 8.352200 | 16842 / 7561 |
| rotterdam->frankfurt-am-main | 62.994150 / 100.933800 | 45.987700 / 54.061000 | 55472 / 33354 |
| ruhr-duisburg->rotterdam | 37.750850 / 51.801200 | 6.457800 / 7.313900 | 39499 / 6988 |
| ruhr-duisburg->frankfurt-am-main | 53.049750 / 68.222100 | 17.768650 / 19.064800 | 49094 / 15024 |
| frankfurt-am-main->rotterdam | 65.761550 / 80.258100 | 50.016650 / 52.517400 | 56717 / 35891 |
| frankfurt-am-main->ruhr-duisburg | 21.057700 / 23.006900 | 9.429850 / 10.480600 | 25685 / 9266 |

### eu-astar-first

[Raw samples](results/week15-eu-astar-first.json), SHA-256 `78726fd8beefe6d07cb6b47ad7ff29e61064f891e8206373da68c266c4c11468`.

| Query | Dijkstra median / P95 ms | A* median / P95 ms | Expanded Dijkstra / A* |
|---|---:|---:|---:|
| rotterdam->ruhr-duisburg | 11.906250 / 13.219300 | 7.498900 / 7.939300 | 16842 / 7561 |
| rotterdam->frankfurt-am-main | 63.454750 / 74.144500 | 43.784650 / 47.748100 | 55472 / 33354 |
| ruhr-duisburg->rotterdam | 35.051500 / 36.932700 | 6.149450 / 7.198300 | 39499 / 6988 |
| ruhr-duisburg->frankfurt-am-main | 52.102450 / 65.361700 | 18.189050 / 20.025200 | 49094 / 15024 |
| frankfurt-am-main->rotterdam | 62.804050 / 69.982800 | 49.996800 / 61.085000 | 56717 / 35891 |
| frankfurt-am-main->ruhr-duisburg | 20.703250 / 21.782500 | 9.158200 / 10.207200 | 25685 / 9266 |

### dev-mini

[Raw samples](results/week15-dev-mini.json), SHA-256 `f6d46091722b6695fd75ca96d413679b5a2addfba904b0c751cea9ba1f1da22a`.

| Query | Dijkstra median / P95 ms | A* median / P95 ms | Expanded Dijkstra / A* |
|---|---:|---:|---:|
| forward | 0.006900 / 0.017000 | 0.009700 / 0.016200 | 6 / 4 |
| reverse | 0.006050 / 0.011200 | 0.005500 / 0.008100 | 6 / 4 |
| zero | 0.003900 / 0.006500 | 0.003700 / 0.007600 | 1 / 1 |

### Full-EU process memory

| Order | Algorithm | Loaded + audit peak MiB | Post-search peak MiB | Additional high-water MiB |
|---|---|---:|---:|---:|
| eu-dijkstra-first | dijkstra | 789.91 | 789.91 | 0.00 |
| eu-dijkstra-first | astar | 790.26 | 790.26 | 0.00 |
| eu-astar-first | astar | 790.10 | 790.10 | 0.00 |
| eu-astar-first | dijkstra | 790.15 | 790.15 | 0.00 |

A*/Dijkstra median ratios across both EU orders: 0.171–0.796.
These are observations for pinned cases, not a speedup guarantee or API SLA.
Similar whole-process peaks do not establish adjacency or A* memory improvement.
All 900 timed calls (720 EU + 180 dev-mini) passed driver correctness checks.
An independent calculation rechecked all 30-sample medians/P95, identities, hashes,
optimized build, graph counts, cross-strategy physical optima and reported ratios.
The original W10 restriction audit is not rerun inside each timed search.

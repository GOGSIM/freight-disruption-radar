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

After [Release build](../../cpp-router/README.md), from repository root with
`PYTHONPATH` pointing to the actual new module directory:

```sh
set -eu
uv run python -m scripts.materialize_eu_graph --output build/week15/eu-full
uv run python -m scripts.benchmark_router --native-dir build/week15/native --manifest build/week15/eu-full/manifest.yaml --cases data/packs/eu-nl-de-be-2024/routing/control-routes.json --iterations 30 --warmup 3 --order dijkstra-first --output build/week15/eu-dijkstra-first.json
uv run python -m scripts.benchmark_router --native-dir build/week15/native --manifest build/week15/eu-full/manifest.yaml --cases data/packs/eu-nl-de-be-2024/routing/control-routes.json --iterations 30 --warmup 3 --order astar-first --output build/week15/eu-astar-first.json
```

Use the same native directory for both `PYTHONPATH` and `--native-dir`, including
Release for multi-config builds. Run without concurrent local builds/tests/training.
Raw fields include native/driver/input hashes, compiler/configuration, worker IDs,
all samples and process-memory phases. Recompute medians/P95 from those samples
before relying on a table. A smoke report is correctness evidence only.

This is W15 documentation/rehearsal; W16 final benchmark remains a separate task.

## Fresh results — 18 November 2026

Measured clean code: `e33e5cd16b1683b93df7d89ecbcbaffe0224ed20`.
Windows 11 x64, Python 3.12.14, GCC 16.1.0 Release (`-O3 -DNDEBUG`).
Optional strip was disabled for the Unicode Windows workspace; search remains optimized.
UTF-8 was enabled for Git identity capture. Local dependency reuse is not a clean-clone proof.
Published raw JSON uses LF line endings; hashes below describe those exact published bytes.

### eu-dijkstra-first

[Raw samples](results/week15-eu-dijkstra-first.json), SHA-256 `fadc57f2b11c49613610717010598ceba408baa2a0906d486e74721e85d4fe37`.

| Query | Dijkstra median / P95 ms | A* median / P95 ms | Expanded Dijkstra / A* |
|---|---:|---:|---:|
| rotterdam->ruhr-duisburg | 11.322300 / 13.918200 | 6.489050 / 7.771600 | 16842 / 7561 |
| rotterdam->frankfurt-am-main | 58.721500 / 73.521100 | 44.041000 / 46.425500 | 55472 / 33354 |
| ruhr-duisburg->rotterdam | 32.320600 / 36.650100 | 5.355750 / 6.120800 | 39499 / 6988 |
| ruhr-duisburg->frankfurt-am-main | 47.526400 / 60.274100 | 16.324000 / 19.151100 | 49094 / 15024 |
| frankfurt-am-main->rotterdam | 60.433700 / 68.891600 | 45.772550 / 49.736300 | 56717 / 35891 |
| frankfurt-am-main->ruhr-duisburg | 20.316950 / 21.640400 | 9.287550 / 11.384400 | 25685 / 9266 |

### eu-astar-first

[Raw samples](results/week15-eu-astar-first.json), SHA-256 `458a9918c6fdd1c764983a4b3ad7dc99c5683b094f2132758dcc245c7edb9742`.

| Query | Dijkstra median / P95 ms | A* median / P95 ms | Expanded Dijkstra / A* |
|---|---:|---:|---:|
| rotterdam->ruhr-duisburg | 11.057000 / 12.440900 | 5.973900 / 7.218000 | 16842 / 7561 |
| rotterdam->frankfurt-am-main | 59.733900 / 82.464400 | 42.302550 / 46.810000 | 55472 / 33354 |
| ruhr-duisburg->rotterdam | 32.755450 / 35.469000 | 5.755850 / 7.400700 | 39499 / 6988 |
| ruhr-duisburg->frankfurt-am-main | 49.242100 / 76.615100 | 16.570050 / 18.905200 | 49094 / 15024 |
| frankfurt-am-main->rotterdam | 59.699800 / 76.207100 | 47.924100 / 56.176700 | 56717 / 35891 |
| frankfurt-am-main->ruhr-duisburg | 20.433550 / 22.253500 | 7.741150 / 8.827300 | 25685 / 9266 |

### dev-mini

[Raw samples](results/week15-dev-mini.json), SHA-256 `d75e5796e591347ac0c4533152e004aa68599697682e7a7f25a9a2d0781aebf3`.

| Query | Dijkstra median / P95 ms | A* median / P95 ms | Expanded Dijkstra / A* |
|---|---:|---:|---:|
| forward | 0.006100 / 0.007900 | 0.006500 / 0.014800 | 6 / 4 |
| reverse | 0.005650 / 0.007300 | 0.005800 / 0.007300 | 6 / 4 |
| zero | 0.003800 / 0.004300 | 0.003800 / 0.005300 | 1 / 1 |

### Full-EU process memory

| Order | Algorithm | Loaded + audit peak MiB | Post-search peak MiB | Additional high-water MiB |
|---|---|---:|---:|---:|
| eu-dijkstra-first | dijkstra | 790.94 | 790.94 | 0.00 |
| eu-dijkstra-first | astar | 790.04 | 790.04 | 0.00 |
| eu-astar-first | astar | 790.13 | 790.13 | 0.00 |
| eu-astar-first | dijkstra | 790.09 | 790.09 | 0.00 |

A*/Dijkstra median ratios across both EU orders: 0.166–0.803.
These are observations for pinned cases, not a speedup guarantee or API SLA.
Similar whole-process peaks do not establish adjacency or A* memory improvement.
All 900 timed calls (720 EU + 180 dev-mini) passed driver correctness checks.
An independent calculation rechecked all 30-sample medians/P95, identities, hashes,
optimized build, graph counts, cross-strategy physical optima and reported ratios.
The original W10 restriction audit is not rerun inside each timed search.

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

Fresh results and independent recalculation are added after the measured commit.
This is W15 documentation/rehearsal; W16 final benchmark remains a separate task.

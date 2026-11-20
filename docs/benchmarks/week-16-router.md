# W16 final router benchmark — component candidate

Fresh measurements use the clean component candidate after runtime correctness and
freeze inventory commits. Joint release acceptance remains pending W15 integration.
Later evidence/document-only commits do not change this measured revision.

Method: existing benchmark driver, full EU v2 (148844 states / 162787 directed
transitions), six directions, both launch orders; dev-mini forward/reverse/zero
control. Three warmups, 30 isolated sequential samples per algorithm/case.
Before=Dijkstra, after=A* on identical inputs; no revision speedup or default
change. Timing includes pybind call/search/conversion, excludes IO/validation.
P95 uses nearest rank `ceil(0.95*n)`. Process high-water memory includes Python,
snapshot/audit/native/results; a zero delta is not proof of memory improvement.
No machine-dependent CI thresholds; W13/W15 raw evidence stays untouched.

## Fresh results — 20 November 2026

Measured clean code: `adbb5d2057f2d7811426a096c06395d3d9dc7215`.
Component-source commit: `2d8d6d645e7e6c5f6fa4789ad89519d303e5d6fc` (full source/tree and 86 canonical-file hashes in the freeze inventory).
Windows 11 x64, Python 3.12.14, GCC 16.1.0 Release (`-O3 -DNDEBUG`), Ninja, pybind11 3.1.0.
Fresh native SHA-256: `1abdf773b2c30227753f4d1bbf7a4c4e6c648a9cc7679c5749f5c8ea6a9c9355`.
All 61 freshly built CTest cases passed before measurements; all local builds/tests had finished.
Optional strip was disabled for the Unicode Windows workspace; an ASCII copy of the matching
installed Python import library avoided a MinGW path limitation. Search remains optimized.
UTF-8 was enabled for Git identity capture. Cached dependencies are not a clean-clone proof;
fresh Linux image/DB evidence is a separate CI acceptance, not these timings.
Published raw JSON uses LF; hashes below describe its exact Git bytes.
Input hashes in raw records describe actual measured files; the freeze inventory uses Git-normalized source bytes.

### eu-dijkstra-first

[Raw samples](results/week16-eu-dijkstra-first.json), SHA-256 `b8d9b6268c44b2599ddc9ab4fe477cc87d757fce1b46af29a09e5e75514404c2`.

| Query | Dijkstra median / P95 ms | A* median / P95 ms | Expanded Dijkstra / A* |
|---|---:|---:|---:|
| rotterdam->ruhr-duisburg | 9.168550 / 10.520000 | 5.525700 / 7.993500 | 16842 / 7561 |
| rotterdam->frankfurt-am-main | 48.292300 / 58.534300 | 40.032550 / 47.818600 | 55472 / 33354 |
| ruhr-duisburg->rotterdam | 27.627650 / 35.096700 | 4.623350 / 5.273500 | 39499 / 6988 |
| ruhr-duisburg->frankfurt-am-main | 39.484700 / 65.705100 | 12.546850 / 18.023700 | 49094 / 15024 |
| frankfurt-am-main->rotterdam | 47.032100 / 50.722400 | 40.944700 / 44.346000 | 56717 / 35891 |
| frankfurt-am-main->ruhr-duisburg | 17.742700 / 21.086000 | 6.178650 / 6.579600 | 25685 / 9266 |

### eu-astar-first

[Raw samples](results/week16-eu-astar-first.json), SHA-256 `c2570108b61f0b5a27d21a8f5d7238acdd76ebe6dde708f1d6933cde10c50582`.

| Query | Dijkstra median / P95 ms | A* median / P95 ms | Expanded Dijkstra / A* |
|---|---:|---:|---:|
| rotterdam->ruhr-duisburg | 9.081500 / 10.484000 | 5.097100 / 6.126300 | 16842 / 7561 |
| rotterdam->frankfurt-am-main | 45.127100 / 50.068800 | 39.868050 / 43.690300 | 55472 / 33354 |
| ruhr-duisburg->rotterdam | 27.408850 / 33.824100 | 4.713000 / 5.482900 | 39499 / 6988 |
| ruhr-duisburg->frankfurt-am-main | 41.151750 / 43.533100 | 14.593300 / 18.051300 | 49094 / 15024 |
| frankfurt-am-main->rotterdam | 47.136750 / 50.780200 | 40.191250 / 45.357100 | 56717 / 35891 |
| frankfurt-am-main->ruhr-duisburg | 19.428300 / 22.761400 | 6.329950 / 8.033600 | 25685 / 9266 |

### dev-mini

[Raw samples](results/week16-dev-mini.json), SHA-256 `98f873735a23d2a0f1651653fc4c0dcea3c62a4ebde953651624edfbd608a07e`.

| Query | Dijkstra median / P95 ms | A* median / P95 ms | Expanded Dijkstra / A* |
|---|---:|---:|---:|
| forward | 0.005700 / 0.010000 | 0.005900 / 0.010200 | 6 / 4 |
| reverse | 0.005600 / 0.010000 | 0.005700 / 0.007600 | 6 / 4 |
| zero | 0.003700 / 0.005300 | 0.003700 / 0.003900 | 1 / 1 |

### Full-EU process memory

| Order | Algorithm | Loaded + audit peak MiB | Post-search peak MiB | Additional high-water MiB |
|---|---|---:|---:|---:|
| eu-dijkstra-first | dijkstra | 790.78 | 790.78 | 0.00 |
| eu-dijkstra-first | astar | 790.34 | 790.34 | 0.00 |
| eu-astar-first | astar | 790.26 | 790.26 | 0.00 |
| eu-astar-first | dijkstra | 789.90 | 789.90 | 0.00 |

A*/Dijkstra median ratios across both EU orders: 0.167–0.883;
expanded-node ratios 0.177–0.633.
These are observations for pinned cases, not a speedup guarantee or API SLA.
Similar whole-process peaks do not establish adjacency or A* memory improvement.
All 900 timed calls (720 EU + 180 dev-mini) passed driver correctness checks.
An independent calculation rechecked all 30-sample medians/nearest-rank P95, identities, hashes,
optimized build, graph counts, cross-strategy physical optima, expanded/median ratios
and bytes-to-MiB/high-water arithmetic. It does not import the driver summary functions.
The original W10 restriction audit is not rerun inside each timed search.

## Reproduce

Use the README development prerequisites (uv, CMake, Ninja and a working C++20
compiler environment). From the repository root, explicitly build into the same
directory supplied to the import check and every benchmark worker:

```sh
set -eu
uv sync --all-extras
cmake -S cpp-router -B build/week16/native -G Ninja \
  -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON \
  -DFREIGHT_ROUTER_BUILD_PYTHON_MODULE=ON \
  -DPython3_EXECUTABLE="$(uv run python -c 'import sys; print(sys.executable)')" \
  -Dpybind11_DIR="$(uv run python -m pybind11 --cmakedir)"
cmake --build build/week16/native --config Release --parallel
ctest --test-dir build/week16/native -C Release --output-on-failure
router_native_dir="$PWD/build/week16/native"
# If using a multi-config generator, select build/week16/native/Release instead.
export PYTHONPATH="$router_native_dir"
uv run python -c 'import freight_router_py as native; print(native.__file__); print(native.build_metadata)'
uv run python -m scripts.materialize_eu_graph --output build/week16/eu-full
uv run python -m scripts.benchmark_router --native-dir "$router_native_dir" --manifest build/week16/eu-full/manifest.yaml --cases data/packs/eu-nl-de-be-2024/routing/control-routes.json --iterations 30 --warmup 3 --order dijkstra-first --output build/week16/eu-dijkstra-first.json
uv run python -m scripts.benchmark_router --native-dir "$router_native_dir" --manifest build/week16/eu-full/manifest.yaml --cases data/packs/eu-nl-de-be-2024/routing/control-routes.json --iterations 30 --warmup 3 --order astar-first --output build/week16/eu-astar-first.json
uv run python -m scripts.benchmark_router --native-dir "$router_native_dir" --manifest data/sample/dev-mini/manifest.yaml --cases docs/benchmarks/cases/dev-mini.json --iterations 30 --warmup 3 --order dijkstra-first --output build/week16/dev-mini.json
```

Use a clean code commit, no concurrent local tests/build/training, and stop on
the first failed command. Verify the imported module path, Release/NDEBUG and
finite correctness-checked samples; smoke mode is not a performance result.
Use `statistics.median(samples)` and `sorted(samples)[ceil(.95*len(samples))-1]`
to recalculate each row, and divide raw memory bytes by 1048576 for MiB.
Publication copies JSON to LF before computing Git-byte hashes. Never overwrite
W13/W15 raw results or describe these per-machine observations as a service SLA.

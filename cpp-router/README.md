# Native router

C++20 routing core, optional pybind11 module, Catch2 regressions and benchmark.

- [Architecture and ownership](../docs/routing/cpp-architecture.md)
- [Dijkstra, A*, risk and numerical contracts](../docs/routing/algorithms.md)
- [Routing benchmark and raw evidence](../docs/benchmarks/week-16-router.md)
- [Scenario rehearsal and startup modes](../docs/routing/scenario-rehearsal.md)

Run from the repository root. Prerequisites: Python 3.11–3.13, uv, CMake ≥3.25,
an installed C++20 compiler and its build tool. Catch2 3.7.1 is downloaded on
the first configure unless already provided. This example uses Ninja:

```sh
set -eu
uv sync --all-extras
cmake -S cpp-router -B build/router -G Ninja \
  -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON \
  -DFREIGHT_ROUTER_BUILD_PYTHON_MODULE=ON \
  -DPython3_EXECUTABLE="$(uv run python -c 'import sys; print(sys.executable)')" \
  -Dpybind11_DIR="$(uv run python -m pybind11 --cmakedir)"
cmake --build build/router --config Release --parallel
ctest --test-dir build/router -C Release --output-on-failure
PYTHONPATH=build/router uv run python cpp-router/tests/pybind_import_check.py
```

On Windows choose a working compiler environment first. A default NMake
configure requires `nmake`; CMake alone does not install a compiler. With a
multi-config generator the module normally lives in `build/router/Release`.
Use the Python executable, headers and import library from the same environment;
the compiler runtime DLLs must be resolvable. The W15 local evidence uses GCC
on Windows, not a claimed MSVC validation. Prefer an ASCII build path when using
tools that cannot handle Unicode paths.

The native module is a library, not a server executable. The benchmark executable
is `freight_router_benchmark`; HTTP routing is served by the Python API. Building
only the library does not start PostGIS, load ML artifacts or satisfy full-stack
readiness. See the main [README](../README.md) for Compose.

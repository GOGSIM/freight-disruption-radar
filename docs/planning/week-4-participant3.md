# Week 4 — participant 3

Owner: participant №3, Python Backend / ETL / routing integration.

## Implemented in this slice

- Added a road graph provider for the W4 boundary:
  - validates `road_nodes.csv`;
  - validates directed `road_edges.csv`;
  - rejects duplicate IDs, missing endpoints, invalid distances and invalid risks;
  - emits a GraphSnapshot-shaped payload matching `contracts/graph-snapshot-v0.md`.
- Added ETL CLI support:

```sh
python -m etl.cli ingest road-graph --manifest data/sample/dev-mini/manifest.yaml
```

- Added a FastAPI routing adapter for `POST /api/v1/routes/compare`.
- Added coordinate-to-nearest-road-node resolution.
- FastAPI now calls `freight_router_py.shortest_path_from_snapshot`; the
  production route path is GraphSnapshot -> C++ -> pybind11 -> FastAPI.
- Added GeoJSON route geometry in the API response.
- Added C++ `build_graph(const GraphSnapshot&)` conversion with typed
  `GraphLoadError` errors.
- Added pybind11 v0 module source. The module is enabled by default in CMake:

```sh
cmake -S cpp-router -B build
cmake --build build
ctest --test-dir build --output-on-failure
```

CTest includes `freight_router_py_import`, which imports the pybind module and
checks the dev-mini route `[101, 103, 105]` with distance `3000`.

## Current behavior

For `dev-mini`, requests such as:

```json
{
  "data_pack": "dev-mini",
  "origin_node_id": 1,
  "destination_node_id": 6
}
```

return the directed shortest route:

```text
edge_ids = [101, 103, 105]
distance_m = 3000
graph_version = dev-mini-v1
safest.status = unavailable
```

Coordinate requests resolve each endpoint to the nearest road node before routing.
Each endpoint must be provided by exactly one input mode: node ID or coordinate.

## Limits that remain outside this repo state

- A real OSM extract is not committed to the repository.
- The current DB migration does not yet contain W4 `road_nodes`, `road_edges`,
  or `zone_connectors` tables.
- The frontend is still a bootstrap route-planner shell, not the final MapLibre
  map layer integration.
- The local Windows C++ toolchain currently fails before compilation because the
  SDK cache path is inaccessible. The pybind CTest is wired in but could not be
  executed in this local environment.


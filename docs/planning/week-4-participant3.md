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

# Real OSM snapshot, including an idempotent PostGIS load
alembic upgrade head
python -m etl.cli ingest road-graph \
  --manifest data/sample/osm-houston-downtown/manifest.yaml \
  --database-url "$DATABASE_URL"
```

- Added a FastAPI routing adapter for `POST /api/v1/routes/compare`.
- Added coordinate-to-nearest-road-node resolution.
- FastAPI preloads a `freight_router_py.RouterGraph`; the production route path
  is GraphSnapshot -> C++ -> pybind11 -> FastAPI without a Python shortest-path
  implementation.
- Added `GET /api/v1/roads` and ordered route geometry assembled from
  `core.road_edges` by the C++ result's `edge_ids`.
- Added a real OSM Houston data pack with source timestamp, SHA-256 and ODbL
  attribution. `dev-mini` remains only a deterministic unit-test fixture.
- Added an Alembic PostGIS migration for `road_nodes`, `road_edges`,
  `freight_zones`, and `zone_connectors`.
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
  "origin_node_id": "1",
  "destination_node_id": "6"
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

## Verification

CI builds the pybind module by default, runs its native import test, exercises
the real OSM request through FastAPI -> pybind11 -> C++, migrates a PostGIS 16
database, loads the same OSM snapshot, and checks ordered edge geometry. Route
and road IDs cross the JSON boundary as decimal strings so PostgreSQL `bigint`
precision is preserved in JavaScript.


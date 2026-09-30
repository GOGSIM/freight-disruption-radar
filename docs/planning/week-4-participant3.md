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
- Added directed shortest-path routing over the local graph snapshot.
- Added GeoJSON route geometry in the API response.
- Added C++ `GraphSnapshot` to `Graph` conversion.
- Added pybind11 v0 module source behind an explicit CMake option:

```sh
cmake -S cpp-router -B build -DFREIGHT_ROUTER_BUILD_PYTHON_MODULE=ON
```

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
```

Coordinate requests resolve each endpoint to the nearest road node before routing.

## Limits that remain outside this repo state

- A real OSM extract is not committed to the repository.
- The current DB migration does not yet contain W4 `road_nodes`, `road_edges`,
  or `zone_connectors` tables.
- The frontend is still a bootstrap route-planner shell, not the final MapLibre
  map layer integration.
- The local Windows C++ toolchain currently fails before compilation because the
  SDK cache path is inaccessible; Python/API tests cover the W4 vertical slice.


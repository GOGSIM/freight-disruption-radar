# GraphLoader interface contract v0

Status: implemented and tested in Week 2 for participants №2 and №3.

## Public C++ API

```cpp
Graph build_graph(const GraphSnapshot& snapshot);
```

`GraphSnapshot` is a non-owning view. Python and pybind11 keep every backing
buffer alive until `build_graph` returns. The returned `Graph` owns its nodes
and edges and does not retain spans, string views, or Python references.

## Validation order

1. `data_pack_id` and `graph_version` are not empty.
2. Node arrays have equal lengths.
3. Edge arrays have equal lengths.
4. Coordinates are finite and latitude/longitude are within valid ranges.
5. Node IDs are unique.
6. Edge IDs are unique.
7. Every edge endpoint exists in `node_ids`.
8. Every edge distance is finite and strictly positive.
9. Every base risk is finite and belongs to `[0, 1]`.

## Error contract

Invalid input throws `GraphLoadError`. Its `code()` identifies the stable
machine-readable category. Its optional `index()` identifies the offending
node or edge position when one exists. `what()` contains a human-readable
diagnostic and is not an API key.

| Error code | Meaning |
|---|---|
| `invalid_metadata` | Required snapshot metadata is empty or invalid |
| `node_array_size_mismatch` | Node arrays do not have one common length |
| `edge_array_size_mismatch` | Edge arrays do not have one common length |
| `duplicate_node_id` | A node ID occurs more than once |
| `duplicate_edge_id` | An edge ID occurs more than once |
| `missing_edge_endpoint` | `edge_from` or `edge_to` references an absent node |
| `invalid_coordinate` | Latitude or longitude is non-finite or out of range |
| `invalid_edge_distance` | Edge distance is non-finite or not positive |
| `invalid_edge_risk` | Base risk is non-finite or outside `[0, 1]` |

The Python adapter maps `GraphLoadError` to a validation error without exposing
C++ implementation details as a server error.

## Atomicity

Loading is all-or-nothing. `build_graph` returns a complete valid `Graph` or
throws. A partially populated graph is never returned or installed as the
active router graph.

## Graph identity (Week 9 additive API)

`Graph::metadata()` returns `const std::optional<GraphMetadata>&`. Loaded graphs
own copies of `data_pack_id`, `graph_version` and `network_release_id`; a manually
constructed `Graph` has no metadata. No input string views survive construction.
The pybind `RouterGraph` exposes these three fields as read-only properties.
Search arguments and RouteResult dictionaries are unchanged. The Python registry
checks native identity before caching a newly constructed graph, on both eager
and lazy loading. An older binding without these properties is unavailable (503),
not an excuse to assume the expected identity. Read-only startup without a binding
remains supported.

Python road manifests may additionally declare `road_geometry_source: file|postgis`
(default `file`). This is deployment metadata, outside the C++ GraphSnapshot payload.
In API geometry `auto` mode it selects the source per pack; a configured database
alone does not turn a new file pack into a PostGIS pack. Explicit global geometry
source overrides remain available. PostGIS reads retain release/version, completeness
and ordered-edge validation. Native readiness covers the configured registry, not a
hardcoded pack/node; the database and ML readiness gates are unchanged.

## Coordinate endpoints in turn-expanded graphs (Week 10)

A manifest may declare `turn_state_file: turn-states.json`. Its checksummed sidecar
maps every state to a physical node and declares exactly one neutral start per
physical node. Coordinate origins use that start; destinations use the physical
node's complete state set. Collocated different physical nodes remain separate.
Explicit NodeIds retain exact-state meaning. Array payload and REST fields do not change.

Native `shortest_path_to_any`, `astar_path_to_any`, `shortest_path_with_risk_to_any`
and `risk_aware_path_to_any` accept one source and a sequence of target NodeIds.
They run the existing search engine once and return the selected target in `nodes`.
An empty target set or any unknown target has `invalid_target`; duplicates are allowed.
Python targets require exact signed int64, like scalar endpoints. A source in the
set produces the usual zero route. An old binding without set methods is unavailable
for a turn-expanded snapshot and is not cached. Existing scalar methods remain compatible.

## Typed boundary

| Field | NumPy dtype | C++ type |
|---|---|---|
| `node_ids` | `int64` | `NodeId` |
| `node_lat` | `float64` | `double` |
| `node_lon` | `float64` | `double` |
| `edge_ids` | `int64` | `EdgeId` |
| `edge_from` | `int64` | `NodeId` |
| `edge_to` | `int64` | `NodeId` |
| `edge_distance` | `float64` | `double` |
| `edge_base_risk` | `float32` | `float` |
| `network_release_id` | `int64` | `std::int64_t` |

The first binding version accepts C-contiguous arrays. Supporting strided or
non-native-endian buffers requires an explicit later contract revision.

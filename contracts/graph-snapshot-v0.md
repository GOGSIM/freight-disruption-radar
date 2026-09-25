# GraphSnapshot batch contract v0

Status: bootstrap contract for review by participants №2 and №3.

## Purpose

Python loads one road-network snapshot into the C++ router in a single batch.
C++ does not query PostgreSQL. The boundary uses typed contiguous arrays so a
large graph does not cross the Python/C++ boundary as millions of dictionaries.

## Metadata

| Field | Boundary type | Meaning |
|---|---|---|
| `data_pack_id` | UTF-8 string | Data pack that owns the graph |
| `graph_version` | UTF-8 string | Version of the derived graph |
| `network_release_id` | int64 | FK to `meta.dataset_releases.id` |
| `node_count` | int64 | Number of entries in every node array |
| `edge_count` | int64 | Number of entries in every edge array |

`node_count` and `edge_count` are derived from the arrays by the C++ view. A
serialized producer may include them, but their values must match the arrays.

## Typed arrays

| Field | Type | Length |
|---|---|---:|
| `node_ids` | int64 | N |
| `node_lat` | float64 | N |
| `node_lon` | float64 | N |
| `edge_ids` | int64 | M |
| `edge_from` | int64 | M |
| `edge_to` | int64 | M |
| `edge_distance` | float64 | M |
| `edge_base_risk` | float32 | M |

The C++ representation is `freight_router::GraphSnapshot` in
`cpp-router/include/freight_router/graph_snapshot.hpp`. It is a non-owning view;
the Python binding must keep the backing arrays alive until graph construction
finishes.

## Invariants

1. `NodeId` and `EdgeId` are signed 64-bit integers.
2. `core.road_edges.id == C++ EdgeId`. IDs cross the boundary unchanged and are
   never renumbered by the router.
3. Node IDs and edge IDs are unique inside a snapshot.
4. Every `edge_from` and `edge_to` references an ID present in `node_ids`.
5. The graph is directed. A reverse traversal requires a separate reverse edge.
6. All arrays in a node or edge group have the same length.
7. `edge_distance` is finite and strictly positive.
8. `edge_base_risk` is finite and lies in `[0, 1]`.
9. An invalid snapshot is rejected as a whole; partial graph construction is
   not part of this contract.

Validation and conversion to adjacency storage are implementation work for the
following weeks; this document only freezes the module boundary.

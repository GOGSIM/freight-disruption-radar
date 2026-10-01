# Zone-to-road connector requirements v0

Status: Week 3 requirements for participants №1, №2 and №3.

## Purpose and ownership boundary

Freight zones do not join directly to road edges. ETL resolves each versioned
zone to one eligible road node before routing. The C++ router receives only the
resolved `NodeId`; it does not inspect polygons, query PostGIS, or choose road
classes.

- №1 owns schema, spatial indexes and constraints.
- №3 owns ETL, PostGIS endpoint resolution and persistence.
- №2 owns the stable `NodeId` boundary and consumes resolved connectors.

## Required inputs

- stable `zone_id` and `zone_release_id`;
- `network_release_id` and `graph_version`;
- valid zone polygon/multipolygon;
- explicit eligible road classes from the data-pack manifest;
- positive `CONNECTOR_MAX_DISTANCE_M`;
- connector policy version.

Distances are calculated in metres using geography or a suitable projected CRS,
never raw longitude/latitude degrees.

## Deterministic algorithm

1. Compute `ST_PointOnSurface(zone.geom)`.
2. Consider nodes from the requested immutable graph snapshot and eligible road
   classes only.
3. Select the smallest `(distance_m, NodeId)` pair.
4. Resolve the connector only when distance is at most
   `CONNECTOR_MAX_DISTANCE_M`.
5. Otherwise persist an unresolved result with a reason; do not run routing and
   do not silently use the globally nearest node.

## Output contract

| Field | Requirement |
|---|---|
| `zone_id` | stable internal zone ID |
| `zone_release_id` | exact source zone release |
| `network_release_id` | exact road-network release |
| `graph_version` | immutable graph version |
| `road_node_id` | int64 when resolved; null when unresolved |
| `method` | `point_on_surface_nearest` or `manual` |
| `connector_distance_m` | finite non-negative value when resolved |
| `status` | `resolved` or `unresolved` |
| `unresolved_reason` | null when resolved; machine-readable reason otherwise |
| `policy_version` | version of classes, threshold and tie-break policy |
| `validated` | explicit review/quality flag |

Recommended unresolved reasons are `invalid_zone_geometry`,
`no_eligible_nodes`, and `beyond_max_distance`.

## Manual override

A manual connector is an explicit versioned record with `method="manual"`,
review provenance, and a node from the same `network_release_id` and
`graph_version`. Hidden hardcoded fallbacks are forbidden.

## Routing hand-off

Both origin and destination must be resolved against the same graph identity.
Different zones may resolve to the same node; routing then returns `ok`, the one
node, an empty edge list and distance `0.0`. An unresolved connector prevents a
C++ call and maps to an API/domain status rather than `RouteStatus::unreachable`.

## dev-mini example

| Zone | Road node | Expected status |
|---|---:|---|
| `zone-west` | `1` | `resolved` |
| `zone-east` | `6` | `resolved` |

The shortest directed route from node 1 to node 6 is `[101, 103, 105]` with
distance `3000.0` metres.

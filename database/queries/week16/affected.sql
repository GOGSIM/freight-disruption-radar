SELECT a.edge_id::text,a.full_edge_length_m,a.distance_m,
       ST_AsGeoJSON(e.geom)::json AS geometry
FROM analytics.affected_roads(%(hazard_id)s,%(network_release_id)s,
     %(graph_version)s,%(method)s,%(buffer_m)s) a
JOIN core.road_edges e ON e.id=a.edge_id
  AND e.network_release_id=%(network_release_id)s AND e.graph_version=%(graph_version)s
ORDER BY a.edge_id;

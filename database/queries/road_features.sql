-- Reference query for participant #3's road layer endpoint.
-- Parameters: network release, graph version. Scope must come from selected pack.
-- For a regional viewport API, add bbox filtering and an explicit limit/truncation
-- contract before using this full-snapshot query on large networks.
PREPARE road_features(bigint, text) AS
SELECT jsonb_build_object(
    'type', 'FeatureCollection',
    'graph_version', $2,
    'features', COALESCE(jsonb_agg(jsonb_build_object(
        'type', 'Feature',
        'properties', jsonb_build_object('edge_id', e.id::text),
        'geometry', ST_AsGeoJSON(e.geom)::jsonb
    ) ORDER BY e.id), '[]'::jsonb)
) AS collection
FROM core.road_edges e
WHERE e.network_release_id=$1 AND e.graph_version=$2;

-- Reference export, NOT a replacement for the existing REST list/detail contracts.
-- Event releases selected by pack; west/south/east/north (no dateline wrap);
-- UTC inclusive window start/end; optional canonical type code.
-- Caller validates nonempty release scope, finite ordered bbox/time bounds.
-- At most 1000 geometries; truncated must be surfaced, never treated as complete.
PREPARE hazard_features(bigint[], double precision, double precision,
    double precision, double precision, timestamptz, timestamptz, text) AS
WITH matched AS (
    SELECT g.id, jsonb_build_object(
        'type', 'Feature', 'id', g.id::text,
        'geometry', ST_AsGeoJSON(g.geom)::jsonb,
        'properties', jsonb_build_object(
            'hazard_id', h.id::text, 'geometry_key', g.geometry_key,
            'type', t.code, 'severity', h.severity,
            'start_at', h.start_at, 'end_at', h.end_at,
            'source', s.code, 'source_release_id', h.source_release_id::text,
            'source_record_id', h.source_record_id,
            'geometry_source', gs.code, 'geometry_source_release_id', g.source_release_id::text,
            'geometry_method', g.geometry_method, 'geometry_parameters', g.geometry_parameters,
            'confidence', g.confidence, 'provenance_kind', r.provenance_kind)
    ) AS feature
    FROM core.hazard_events h
    JOIN core.hazard_types t ON t.id=h.hazard_type_id
    JOIN core.hazard_geometries g ON g.hazard_id=h.id
    JOIN meta.dataset_releases r ON r.id=h.source_release_id
    JOIN meta.data_sources s ON s.id=r.source_id
    JOIN meta.dataset_releases gr ON gr.id=g.source_release_id
    JOIN meta.data_sources gs ON gs.id=gr.source_id
    WHERE h.source_release_id=ANY($1)
        AND h.start_at <= $7 AND (h.end_at IS NULL OR h.end_at >= $6)
        AND ($8 IS NULL OR t.code=$8)
        AND ST_Intersects(g.geom, ST_MakeEnvelope($2,$3,$4,$5,4326))
    ORDER BY g.id LIMIT 1001
), page AS (SELECT * FROM matched ORDER BY id LIMIT 1000)
SELECT jsonb_build_object('type','FeatureCollection',
    'features', COALESCE((SELECT jsonb_agg(feature ORDER BY id) FROM page),'[]'::jsonb),
    'truncated', (SELECT count(*) > 1000 FROM matched)) AS collection;

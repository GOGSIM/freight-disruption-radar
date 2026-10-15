\set ON_ERROR_STOP on
\pset pager off
BEGIN;
DO $$
DECLARE
    source_id_v bigint;
    release_id_v bigint;
    type_id_v bigint;
    hazard_id_v bigint;
BEGIN
    IF current_database() <> 'freight_w6' THEN
        RAISE EXCEPTION 'Run this learning example only in freight_w6';
    END IF;

    INSERT INTO meta.data_sources(code, name, description)
    VALUES ('w6-learning-demo', 'W6 synthetic learning demo', 'Вымышленные данные для обучения')
    ON CONFLICT (code) DO NOTHING;
    SELECT id INTO STRICT source_id_v FROM meta.data_sources WHERE code='w6-learning-demo';

    INSERT INTO meta.dataset_releases(source_id, provenance_kind, upstream_version,
        synthetic_key, spatial_scope, temporal_scope, schema_version)
    VALUES (source_id_v, 'synthetic', 'v1', 'w6-learning-demo-v1',
        'Synthetic coordinates near 0,0', '2026-10-13', 'w6-learning-v1')
    ON CONFLICT (source_id, provenance_kind, upstream_version, synthetic_key) DO NOTHING;
    SELECT id INTO STRICT release_id_v FROM meta.dataset_releases
    WHERE source_id=source_id_v AND provenance_kind='synthetic'
        AND upstream_version='v1' AND synthetic_key='w6-learning-demo-v1';

    INSERT INTO core.road_nodes(network_release_id, graph_version, source_record_id, geom)
    SELECT release_id_v, 'w6-learning-v1', code, ST_SetSRID(ST_MakePoint(x,y),4326)
    FROM (VALUES ('a',0.0,0.0), ('b',0.01,0.0),
                 ('c',0.0,0.01), ('d',0.01,0.01)) AS points(code,x,y)
    ON CONFLICT (network_release_id, graph_version, source_record_id) DO NOTHING;

    INSERT INTO core.road_edges(network_release_id, graph_version, source_record_id,
        from_node_id, to_node_id, road_class, length_m, geom)
    SELECT release_id_v, 'w6-learning-v1', pair.code, a.id, b.id, 'synthetic',
        ST_Length(ST_MakeLine(a.geom,b.geom)::geography), ST_MakeLine(a.geom,b.geom)
    FROM (VALUES ('demo-road-1','a','b'), ('demo-road-2','c','d')) AS pair(code,start_code,end_code)
    JOIN core.road_nodes a ON a.source_record_id=pair.start_code
        AND a.network_release_id=release_id_v AND a.graph_version='w6-learning-v1'
    JOIN core.road_nodes b ON b.source_record_id=pair.end_code
        AND b.network_release_id=release_id_v AND b.graph_version='w6-learning-v1'
    ON CONFLICT (network_release_id, graph_version, source_record_id) DO NOTHING;

    INSERT INTO core.hazard_types(code,name) VALUES ('w6_demo_flood','Учебное наводнение')
    ON CONFLICT (code) DO NOTHING;
    SELECT id INTO STRICT type_id_v FROM core.hazard_types WHERE code='w6_demo_flood';

    INSERT INTO core.hazard_events(source_release_id,source_record_id,hazard_type_id,start_at,end_at)
    VALUES (release_id_v,'demo-flood-1',type_id_v,'2026-10-13T00:00:00Z','2026-10-14T00:00:00Z')
    ON CONFLICT (source_release_id,source_record_id) DO NOTHING;
    SELECT id INTO STRICT hazard_id_v FROM core.hazard_events
    WHERE source_release_id=release_id_v AND source_record_id='demo-flood-1';

    INSERT INTO core.hazard_geometries(hazard_id,geometry_key,source_release_id,
        geom,geometry_method,confidence)
    VALUES (hazard_id_v,'demo-area',release_id_v,
        ST_Multi(ST_GeomFromText('POLYGON((0.004 -0.001,0.006 -0.001,0.006 0.001,0.004 0.001,0.004 -0.001))',4326)),
        'fixture',1)
    ON CONFLICT (hazard_id,geometry_key) DO NOTHING;
END $$;

-- EXISTS считает дорогу один раз даже при нескольких геометриях события.
CREATE TEMP VIEW w6_learning_result AS
SELECT e.source_record_id AS road, e.length_m,
    EXISTS (
        SELECT 1 FROM core.hazard_events h
        JOIN core.hazard_geometries g ON g.hazard_id=h.id
        WHERE h.source_release_id=r.id AND h.source_record_id='demo-flood-1'
            AND ST_Intersects(e.geom,g.geom)
    ) AS affected
FROM core.road_edges e
JOIN meta.dataset_releases r ON r.id=e.network_release_id
JOIN meta.data_sources s ON s.id=r.source_id
WHERE s.code='w6-learning-demo' AND r.provenance_kind='synthetic'
    AND r.upstream_version='v1' AND r.synthetic_key='w6-learning-demo-v1'
    AND e.graph_version='w6-learning-v1';

DO $$ BEGIN
    IF (SELECT count(*) FROM w6_learning_result) <> 2
        OR (SELECT count(*) FROM w6_learning_result WHERE affected) <> 1
        OR NOT EXISTS (SELECT 1 FROM w6_learning_result WHERE road='demo-road-1' AND affected)
    THEN RAISE EXCEPTION 'Unexpected demo result; changes will not be committed';
    END IF;
END $$;

SELECT road, ROUND(length_m::numeric,2) AS length_m, affected
FROM w6_learning_result ORDER BY road;

-- Суммируется полная длина затронутых направленных участков.
SELECT COUNT(*) AS affected_edges,
    ROUND(COALESCE(SUM(length_m),0)::numeric,2) AS affected_length_m
FROM w6_learning_result WHERE affected;

DROP VIEW w6_learning_result;
COMMIT;

-- Requires foundation_assertions.sql and its expect_failure helper.
INSERT INTO core.hazard_types(code,name) VALUES ('flood','Flood');
INSERT INTO core.hazard_events(source_release_id,source_record_id,hazard_type_id,start_at,end_at,severity)
SELECT r.id,'w5-flood',t.id,'2026-09-15T12:00Z','2026-09-16T12:00Z',0.81
FROM meta.dataset_releases r CROSS JOIN core.hazard_types t
WHERE r.provenance_kind='synthetic' AND t.code='flood'
AND r.source_id=(SELECT id FROM meta.data_sources WHERE code='w2-test-source');
INSERT INTO core.hazard_geometries(hazard_id,geometry_key,source_release_id,geom,geometry_method,confidence)
SELECT id,'area',source_release_id,
    ST_Multi(ST_GeomFromText('POLYGON((0 0,2 0,2 2,0 2,0 0))',4326)),'fixture',1
FROM core.hazard_events WHERE source_record_id='w5-flood';
INSERT INTO core.hazard_geometries(hazard_id,geometry_key,source_release_id,geom,geometry_method,confidence)
SELECT id,'point',source_release_id,ST_GeomFromText('POINT(1 1)',4326),'source',0
FROM core.hazard_events WHERE source_record_id='w5-flood';

SELECT pg_temp.expect_failure($q$INSERT INTO core.hazard_types(code,name) VALUES ('flood','Repeat')$q$,'23505','uq_hazard_types_code');
SELECT pg_temp.expect_failure($q$UPDATE core.hazard_types SET code='Flood'$q$,'23514','ck_hazard_types_code');
SELECT pg_temp.expect_failure($q$UPDATE core.hazard_types SET name=E'\t'$q$,'23514','ck_hazard_types_name');
SELECT pg_temp.expect_failure($q$UPDATE core.hazard_events SET source_record_id=' ' WHERE source_record_id='w5-flood'$q$,'23514','ck_hazard_events_record');
SELECT pg_temp.expect_failure($q$UPDATE core.hazard_events SET source_release_id=-1 WHERE source_record_id='w5-flood'$q$,'23503','fk_hazard_events_release');
SELECT pg_temp.expect_failure($q$UPDATE core.hazard_events SET hazard_type_id=-1 WHERE source_record_id='w5-flood'$q$,'23503','fk_hazard_events_type');
SELECT pg_temp.expect_failure($q$INSERT INTO core.hazard_events(source_release_id,source_record_id,hazard_type_id,start_at) SELECT source_release_id,source_record_id,hazard_type_id,start_at FROM core.hazard_events$q$,'23505','uq_hazard_events_source');
SELECT pg_temp.expect_failure($q$UPDATE core.hazard_events SET end_at=start_at - interval '1 second' WHERE source_record_id='w5-flood'$q$,'23514','ck_hazard_events_period');
SELECT pg_temp.expect_failure($q$UPDATE core.hazard_events SET start_at='-infinity' WHERE source_record_id='w5-flood'$q$,'23514','ck_hazard_events_period');
SELECT pg_temp.expect_failure($q$UPDATE core.hazard_events SET end_at='infinity' WHERE source_record_id='w5-flood'$q$,'23514','ck_hazard_events_period');
SELECT pg_temp.expect_failure($q$UPDATE core.hazard_events SET severity='NaN' WHERE source_record_id='w5-flood'$q$,'23514','ck_hazard_events_severity');
SELECT pg_temp.expect_failure($q$UPDATE core.hazard_events SET severity='Infinity' WHERE source_record_id='w5-flood'$q$,'23514','ck_hazard_events_severity');
SELECT pg_temp.expect_failure($q$UPDATE core.hazard_events SET severity=-0.1 WHERE source_record_id='w5-flood'$q$,'23514','ck_hazard_events_severity');
SELECT pg_temp.expect_failure($q$UPDATE core.hazard_geometries SET confidence=1.1 WHERE hazard_id IN (SELECT id FROM core.hazard_events WHERE source_record_id='w5-flood')$q$,'23514','ck_hazard_geometries_confidence');
SELECT pg_temp.expect_failure($q$UPDATE core.hazard_geometries SET confidence='NaN' WHERE hazard_id IN (SELECT id FROM core.hazard_events WHERE source_record_id='w5-flood')$q$,'23514','ck_hazard_geometries_confidence');
SELECT pg_temp.expect_failure($q$UPDATE core.hazard_geometries SET hazard_id=-1 WHERE hazard_id IN (SELECT id FROM core.hazard_events WHERE source_record_id='w5-flood')$q$,'23503','fk_hazard_geometries_event');
SELECT pg_temp.expect_failure($q$UPDATE core.hazard_geometries SET source_release_id=-1 WHERE hazard_id IN (SELECT id FROM core.hazard_events WHERE source_record_id='w5-flood')$q$,'23503','fk_hazard_geometries_release');
SELECT pg_temp.expect_failure($q$UPDATE core.hazard_geometries SET geometry_key=' ' WHERE hazard_id IN (SELECT id FROM core.hazard_events WHERE source_record_id='w5-flood')$q$,'23514','ck_hazard_geometries_key');
SELECT pg_temp.expect_failure($q$UPDATE core.hazard_geometries SET geometry_key='same' WHERE hazard_id IN (SELECT id FROM core.hazard_events WHERE source_record_id='w5-flood')$q$,'23505','uq_hazard_geometries_key');
SELECT pg_temp.expect_failure($q$UPDATE core.hazard_geometries SET geometry_method='unknown' WHERE hazard_id IN (SELECT id FROM core.hazard_events WHERE source_record_id='w5-flood')$q$,'23514','ck_hazard_geometries_method');
SELECT pg_temp.expect_failure($q$UPDATE core.hazard_geometries SET geometry_parameters='[]' WHERE hazard_id IN (SELECT id FROM core.hazard_events WHERE source_record_id='w5-flood')$q$,'23514','ck_hazard_geometries_parameters');
SELECT pg_temp.expect_failure($q$UPDATE core.hazard_geometries SET geometry_method='buffer' WHERE hazard_id IN (SELECT id FROM core.hazard_events WHERE source_record_id='w5-flood')$q$,'23514','ck_hazard_geometries_buffer');
SELECT pg_temp.expect_failure($q$UPDATE core.hazard_geometries SET geometry_method='buffer',geometry_parameters='{"radius_m":0}' WHERE geometry_key='area' AND hazard_id IN (SELECT id FROM core.hazard_events WHERE source_record_id='w5-flood')$q$,'23514','ck_hazard_geometries_buffer');
SELECT pg_temp.expect_failure($q$UPDATE core.hazard_geometries SET geometry_method='buffer',geometry_parameters='{"radius_m":"500"}' WHERE geometry_key='area' AND hazard_id IN (SELECT id FROM core.hazard_events WHERE source_record_id='w5-flood')$q$,'23514','ck_hazard_geometries_buffer');
SELECT pg_temp.expect_failure($q$UPDATE core.hazard_geometries SET geom='SRID=4326;POINT EMPTY' WHERE hazard_id IN (SELECT id FROM core.hazard_events WHERE source_record_id='w5-flood')$q$,'23514','ck_hazard_geometries_geom');
SELECT pg_temp.expect_failure($q$UPDATE core.hazard_geometries SET geom='SRID=4326;POINT(181 0)' WHERE hazard_id IN (SELECT id FROM core.hazard_events WHERE source_record_id='w5-flood')$q$,'23514','ck_hazard_geometries_geom');
SELECT pg_temp.expect_failure($q$UPDATE core.hazard_geometries SET geom='SRID=4326;GEOMETRYCOLLECTION(POINT(0 0))' WHERE hazard_id IN (SELECT id FROM core.hazard_events WHERE source_record_id='w5-flood')$q$,'23514','ck_hazard_geometries_geom');
SELECT pg_temp.expect_failure($q$UPDATE core.hazard_geometries SET geom='SRID=4326;MULTIPOLYGON(((0 0,2 2,0 2,2 0,0 0)))' WHERE hazard_id IN (SELECT id FROM core.hazard_events WHERE source_record_id='w5-flood')$q$,'23514','ck_hazard_geometries_geom');
SELECT pg_temp.expect_failure($q$DELETE FROM core.hazard_events$q$,'23001','fk_hazard_geometries_event');
SELECT pg_temp.expect_failure($q$DELETE FROM core.hazard_types$q$,'23001','fk_hazard_events_type');

\ir ../queries/hazard_features.sql
DO $$
DECLARE release_id bigint; result record;
BEGIN
    SELECT source_release_id INTO STRICT release_id FROM core.hazard_events WHERE source_record_id='w5-flood';
    EXECUTE format('EXECUTE hazard_features(ARRAY[%s]::bigint[],0,0,1,1,%L,%L,%L)',
        release_id,'2026-09-16T12:00Z','2026-09-17T12:00Z','flood') INTO result;
    IF jsonb_array_length(result.collection->'features') <> 2
        OR result.collection->>'truncated' <> 'false'
        OR result.collection->'features'->0->'properties'->>'source' <> 'w2-test-source'
        OR result.collection->'features'->0->'properties'->>'geometry_method' <> 'fixture'
        OR result.collection->'features'->0->'properties'->>'confidence' <> '1' THEN
        RAISE EXCEPTION 'Boundary/provenance export mismatch: %', result.collection;
    END IF;
    EXECUTE format('EXECUTE hazard_features(ARRAY[%s]::bigint[],0,0,1,1,%L,%L,%L)',
        release_id,'2026-09-17T12:00Z','2026-09-18T12:00Z','flood') INTO result;
    IF result.collection->'features' <> '[]'::jsonb THEN RAISE EXCEPTION 'Time filter failed'; END IF;
    EXECUTE format('EXECUTE hazard_features(ARRAY[%s]::bigint[],10,10,11,11,%L,%L,NULL)',
        release_id,'2026-09-15T12:00Z','2026-09-16T12:00Z') INTO result;
    IF result.collection->'features' <> '[]'::jsonb THEN RAISE EXCEPTION 'BBox filter failed'; END IF;
    EXECUTE format('EXECUTE hazard_features(ARRAY[%s]::bigint[],0,0,1,1,%L,%L,%L)',
        release_id,'2026-09-15T12:00Z','2026-09-16T12:00Z','wildfire') INTO result;
    IF result.collection->'features' <> '[]'::jsonb THEN RAISE EXCEPTION 'Type filter failed'; END IF;
    EXECUTE 'EXECUTE hazard_features(ARRAY[-1]::bigint[],0,0,1,1,''2026-09-15T12:00Z'',''2026-09-16T12:00Z'',NULL)' INTO result;
    IF result.collection->'features' <> '[]'::jsonb THEN RAISE EXCEPTION 'Release filter failed'; END IF;
    UPDATE core.hazard_events SET end_at=NULL,severity=NULL WHERE source_record_id='w5-flood';
    EXECUTE format('EXECUTE hazard_features(ARRAY[%s]::bigint[],0,0,1,1,%L,%L,NULL)',
        release_id,'2026-10-01T00:00Z','2026-10-02T00:00Z') INTO result;
    IF jsonb_array_length(result.collection->'features') <> 2 THEN RAISE EXCEPTION 'Unknown end excluded'; END IF;
    UPDATE core.hazard_events SET end_at=start_at WHERE source_record_id='w5-flood';
    UPDATE core.hazard_geometries SET geometry_method='buffer',geometry_parameters='{"radius_m":500}'
        WHERE geometry_key='area' AND hazard_id IN (SELECT id FROM core.hazard_events WHERE source_record_id='w5-flood');
    UPDATE core.hazard_geometries SET geom='SRID=4326;LINESTRING(0 0,1 1)' WHERE geometry_key='point' AND hazard_id IN (SELECT id FROM core.hazard_events WHERE source_record_id='w5-flood');
    INSERT INTO core.hazard_geometries(hazard_id,geometry_key,source_release_id,geom,geometry_method,confidence)
    SELECT h.id,'page-' || n,h.source_release_id,ST_GeomFromText('POINT(1 1)',4326),'fixture',0.5
    FROM core.hazard_events h CROSS JOIN generate_series(1,999) n WHERE h.source_record_id='w5-flood';
    EXECUTE format('EXECUTE hazard_features(ARRAY[%s]::bigint[],0,0,1,1,%L,%L,NULL)',
        release_id,'2026-09-15T12:00Z','2026-09-15T12:00Z') INTO result;
    IF jsonb_array_length(result.collection->'features') <> 1000
        OR result.collection->>'truncated' <> 'true' THEN RAISE EXCEPTION 'Limit/truncation failed'; END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_indexes WHERE schemaname='core'
        AND indexname='ix_hazard_geometries_geom' AND indexdef LIKE '%USING gist%') THEN
        RAISE EXCEPTION 'Missing hazard GiST index';
    END IF;
END $$;
DEALLOCATE hazard_features;

-- Provider vocabulary and FEMA MultiPoint must survive storage and GeoJSON export.
DO $$
DECLARE method_v text; geometry_v geometry;
BEGIN
    FOREACH method_v IN ARRAY ARRAY['bbox','source-geojson','designated-area-centroid','designated-area-centroids'] LOOP
        geometry_v := CASE method_v
            WHEN 'bbox' THEN ST_GeomFromText('POLYGON((0 0,1 0,1 1,0 0))',4326)
            WHEN 'designated-area-centroids' THEN ST_GeomFromText('MULTIPOINT((0 0),(1 1))',4326)
            ELSE ST_GeomFromText('POINT(0 0)',4326) END;
        INSERT INTO core.hazard_geometries(hazard_id,geometry_key,source_release_id,geom,geometry_method,confidence)
        SELECT id,'provider-'||method_v,source_release_id,geometry_v,method_v,0.5
        FROM core.hazard_events WHERE source_record_id='w5-flood';
    END LOOP;
    IF NOT EXISTS (SELECT 1 FROM core.hazard_geometries WHERE geometry_method='designated-area-centroids'
        AND ST_AsGeoJSON(geom)::jsonb->>'type'='MultiPoint' AND ST_NumGeometries(geom)=2) THEN
        RAISE EXCEPTION 'FEMA MultiPoint not preserved';
    END IF;
END $$;
SELECT pg_temp.expect_failure($q$UPDATE core.hazard_geometries SET geom='SRID=4326;MULTIPOINT EMPTY' WHERE geometry_method='designated-area-centroids' AND hazard_id IN (SELECT id FROM core.hazard_events WHERE source_record_id='w5-flood')$q$,'23514','ck_hazard_geometries_geom');
SELECT pg_temp.expect_failure($q$UPDATE core.hazard_geometries SET geom='SRID=4326;MULTIPOINT((0 0),(181 0))' WHERE geometry_method='designated-area-centroids' AND hazard_id IN (SELECT id FROM core.hazard_events WHERE source_record_id='w5-flood')$q$,'23514','ck_hazard_geometries_geom');

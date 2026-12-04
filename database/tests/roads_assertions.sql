-- Reuses W2 expect_failure and W3 zones; all changes roll back in the runner.
-- Alembic requires explicit snapshot IDs. Override identity in the reference schema
-- as well so both runners exercise the same rows without advancing its sequences.
INSERT INTO core.road_nodes(id,network_release_id,graph_version,source_record_id,geom)
OVERRIDING SYSTEM VALUE
SELECT 101,source_release_id,'w4-v1','a',ST_SetSRID(ST_MakePoint(0,0),4326)
FROM core.freight_zones WHERE source_record_id='w3-west';
INSERT INTO core.road_nodes(id,network_release_id,graph_version,source_record_id,geom)
OVERRIDING SYSTEM VALUE
SELECT 102,network_release_id,graph_version,'b',ST_SetSRID(ST_MakePoint(1,0),4326)
FROM core.road_nodes WHERE source_record_id='a';
INSERT INTO core.road_edges(id,network_release_id,graph_version,source_record_id,
    from_node_id,to_node_id,road_class,length_m,geom)
OVERRIDING SYSTEM VALUE
SELECT 201,a.network_release_id,a.graph_version,'way:1:0:forward',a.id,b.id,'primary',111319,
    ST_MakeLine(a.geom,b.geom)
FROM core.road_nodes a CROSS JOIN core.road_nodes b
WHERE a.source_record_id='a' AND b.source_record_id='b';
\if :roads_reference_schema
INSERT INTO core.zone_connectors(zone_id,source_release_id,network_release_id,graph_version,
    road_node_id,method,connector_distance_m,status,validated)
SELECT z.id,z.source_release_id,n.network_release_id,n.graph_version,n.id,'manual',0,'resolved',true
FROM core.freight_zones z CROSS JOIN core.road_nodes n
WHERE z.source_record_id='w3-west' AND n.source_record_id='a';
INSERT INTO core.zone_connectors(zone_id,source_release_id,network_release_id,graph_version,
    method,status,reason)
SELECT z.id,z.source_release_id,n.network_release_id,n.graph_version,'point_on_surface_nearest',
    'unresolved','No eligible road within configured threshold'
FROM core.freight_zones z CROSS JOIN core.road_nodes n
WHERE z.source_record_id='w3-east' AND n.source_record_id='a';
\else
INSERT INTO core.zone_connectors(zone_id,network_release_id,graph_version,
    road_node_id,method,connector_distance_m,status,validated)
SELECT z.id,n.network_release_id,n.graph_version,n.id,'manual',0,'resolved',true
FROM core.freight_zones z CROSS JOIN core.road_nodes n
WHERE z.source_record_id='w3-west' AND n.source_record_id='a';
INSERT INTO core.zone_connectors(zone_id,network_release_id,graph_version,
    method,status,reason)
SELECT z.id,n.network_release_id,n.graph_version,'point_on_surface_nearest',
    'unresolved','No eligible road within configured threshold'
FROM core.freight_zones z CROSS JOIN core.road_nodes n
WHERE z.source_record_id='w3-east' AND n.source_record_id='a';
\endif

SELECT pg_temp.expect_failure($q$UPDATE core.road_nodes SET geom='SRID=4326;POINT EMPTY'$q$,'23514','ck_road_nodes_geom');
SELECT pg_temp.expect_failure($q$UPDATE core.road_nodes SET geom='SRID=4326;POINT(181 0)'$q$,'23514','ck_road_nodes_geom');
SELECT pg_temp.expect_failure($q$UPDATE core.road_edges SET length_m=0$q$,'23514','ck_road_edges_length');
SELECT pg_temp.expect_failure($q$UPDATE core.road_edges SET length_m=-1$q$,'23514','ck_road_edges_length');
SELECT pg_temp.expect_failure($q$UPDATE core.road_edges SET length_m='NaN'$q$,'23514','ck_road_edges_length');
SELECT pg_temp.expect_failure($q$UPDATE core.road_edges SET length_m='Infinity'$q$,'23514','ck_road_edges_length');
SELECT pg_temp.expect_failure($q$UPDATE core.road_edges SET from_node_id=-1$q$,'23503','fk_road_edges_from');
SELECT pg_temp.expect_failure($q$UPDATE core.road_edges SET to_node_id=-1$q$,'23503','fk_road_edges_to');
SELECT pg_temp.expect_failure($q$UPDATE core.road_edges SET graph_version='other'$q$,'23503','fk_road_edges_from');
SELECT pg_temp.expect_failure($q$UPDATE core.road_edges SET geom='SRID=4326;LINESTRING EMPTY'$q$,'23514','ck_road_edges_geom');
SELECT pg_temp.expect_failure($q$UPDATE core.zone_connectors SET validated=true WHERE status='unresolved'$q$,'23514','ck_zone_connectors_state');
SELECT pg_temp.expect_failure($q$UPDATE core.zone_connectors SET reason=NULL WHERE status='unresolved'$q$,'23514','ck_zone_connectors_state');
SELECT pg_temp.expect_failure($q$UPDATE core.zone_connectors SET road_node_id=NULL WHERE status='resolved'$q$,'23514','ck_zone_connectors_state');
SELECT pg_temp.expect_failure($q$UPDATE core.zone_connectors SET connector_distance_m='NaN' WHERE status='resolved'$q$,'23514','ck_zone_connectors_state');
SELECT pg_temp.expect_failure($q$UPDATE core.zone_connectors SET connector_distance_m=-1 WHERE status='resolved'$q$,'23514','ck_zone_connectors_state');
SELECT pg_temp.expect_failure($q$UPDATE core.zone_connectors SET graph_version='other' WHERE status='resolved'$q$,'23503','fk_zone_connectors_node');
\if :roads_reference_schema
SELECT pg_temp.expect_failure($q$UPDATE core.zone_connectors SET source_release_id=-1$q$,'23503','fk_zone_connectors_zone');
\else
SELECT pg_temp.expect_failure($q$UPDATE core.zone_connectors SET zone_id=-1 WHERE status='resolved'$q$,'23503','zone_connectors_zone_id_fkey');
\endif
DO $$ BEGIN
    IF (SELECT count(*) FROM core.road_nodes) <> 2
       OR (SELECT count(*) FROM core.road_edges) <> 1
       OR (SELECT count(*) FROM core.zone_connectors WHERE validated AND status='resolved') <> 1 THEN
        RAISE EXCEPTION 'Road fixture or connector eligibility mismatch';
    END IF;
    IF EXISTS (SELECT 1 FROM core.road_edges WHERE source_record_id <> 'way:1:0:forward') THEN
        RAISE EXCEPTION 'Unexpected reverse edge';
    END IF;
END $$;

\ir ../queries/road_features.sql
DO $$
DECLARE edge record; result record;
BEGIN
    SELECT * INTO STRICT edge FROM core.road_edges WHERE source_record_id='way:1:0:forward';
    EXECUTE format('EXECUTE road_features(%s,%L)', edge.network_release_id,edge.graph_version) INTO result;
    IF jsonb_array_length(result.collection->'features') <> 1
       OR result.collection->'features'->0->'properties'->>'edge_id' <> edge.id::text
       OR result.collection->>'graph_version' <> edge.graph_version
       OR result.collection->'features'->0->'geometry' <> ST_AsGeoJSON(edge.geom)::jsonb THEN
        RAISE EXCEPTION 'Road GeoJSON export mismatch';
    END IF;
    EXECUTE format('EXECUTE road_features(%s,%L)', edge.network_release_id,'absent-version') INTO result;
    IF result.collection->'features' <> '[]'::jsonb THEN
        RAISE EXCEPTION 'Road GeoJSON export crossed snapshot boundary';
    END IF;
END $$;
DEALLOCATE road_features;

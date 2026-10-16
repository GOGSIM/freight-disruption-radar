\set ON_ERROR_STOP on
BEGIN;
\ir foundation_assertions.sql
\ir hazards_assertions.sql
DO $$
DECLARE release_v bigint; hazard_v bigint; run_v bigint; count_v integer;
BEGIN
 SELECT source_release_id,id INTO STRICT release_v,hazard_v FROM core.hazard_events WHERE source_record_id='w5-flood';
 -- Same edge IDs in two snapshots: only the requested graph may be counted.
 INSERT INTO core.road_nodes(id,network_release_id,graph_version,source_record_id,geom)
 SELECT n,release_v,v,n::text,ST_SetSRID(ST_MakePoint(n,1),4326)
 FROM generate_series(1,3) n CROSS JOIN (VALUES ('w6-test'),('w6-other')) g(v);
 INSERT INTO core.road_edges(id,network_release_id,graph_version,source_record_id,from_node_id,to_node_id,road_class,length_m,geom)
 SELECT 1,release_v,v,'edge-1',1,2,'test',100,ST_GeomFromText('LINESTRING(0.5 1,1.5 1)',4326)
 FROM (VALUES ('w6-test'),('w6-other')) g(v);
 INSERT INTO core.road_edges(id,network_release_id,graph_version,source_record_id,from_node_id,to_node_id,road_class,length_m,geom)
 VALUES (2,release_v,'w6-test','edge-2',2,3,'test',200,ST_GeomFromText('LINESTRING(2.005 1,2.006 1)',4326));
 run_v := analytics.refresh_impacts(hazard_v,release_v,'w6-test','test-intersects','intersects',0);
 SELECT count(*) INTO count_v FROM analytics.hazard_road_impacts WHERE run_id=run_v;
 IF count_v<>1 THEN RAISE EXCEPTION 'Expected one intersecting edge, got %',count_v; END IF;
 PERFORM analytics.refresh_impacts(hazard_v,release_v,'w6-test','test-intersects','intersects',0);
 IF (SELECT count(*) FROM analytics.hazard_road_impacts WHERE run_id=run_v)<>1 THEN RAISE EXCEPTION 'Repeat creates duplicates'; END IF;
 run_v := analytics.refresh_impacts(hazard_v,release_v,'w6-test','test-near','dwithin',1200);
 IF (SELECT count(*) FROM analytics.hazard_road_impacts WHERE run_id=run_v)<>2
 OR (SELECT sum(full_edge_length_m) FROM analytics.hazard_road_impacts WHERE run_id=run_v)<>300 THEN
 RAISE EXCEPTION 'Radius or length calculation incorrect'; END IF;
 BEGIN
 PERFORM analytics.refresh_impacts(hazard_v,release_v,'w6-test','test-near','dwithin',100);
 RAISE EXCEPTION 'Changed radius accepted';
 EXCEPTION WHEN raise_exception THEN
 IF SQLERRM <> 'Use a new impact version when changing method or radius' THEN RAISE; END IF;
 END;
 -- A failed refresh must preserve saved rows.
 BEGIN
 PERFORM analytics.refresh_impacts(hazard_v,release_v,'missing','bad','intersects',0);
 RAISE EXCEPTION 'Missing graph accepted';
 EXCEPTION WHEN raise_exception THEN
 IF SQLERRM <> 'Unknown or empty graph snapshot' THEN RAISE; END IF;
 END;
 IF EXISTS(SELECT 1 FROM analytics.impact_runs WHERE impact_version='bad') THEN RAISE EXCEPTION 'Failed run persisted'; END IF;
 UPDATE core.hazard_geometries SET geom=ST_Translate(geom,20,0) WHERE hazard_id=hazard_v;
 PERFORM analytics.refresh_impacts(hazard_v,release_v,'w6-test','test-near','dwithin',1200);
 IF EXISTS(SELECT 1 FROM analytics.hazard_road_impacts WHERE run_id=run_v) THEN RAISE EXCEPTION 'Stale rows remain'; END IF;
 IF NOT EXISTS(SELECT 1 FROM analytics.impact_runs WHERE id=run_v) THEN RAISE EXCEPTION 'Zero run lost'; END IF;
END $$;
SELECT 'PASS: W6 snapshot isolation, two methods, idempotency, atomic failure and zero results';
ROLLBACK;

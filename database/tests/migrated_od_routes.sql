\set ON_ERROR_STOP on
BEGIN;
\ir foundation_assertions.sql
\ir hazards_assertions.sql
DO $$
DECLARE rel bigint; hz bigint; z1 bigint; z2 bigint; z3 bigint; c1 bigint; c2 bigint; a bigint; run bigint; x record; n bigint;
BEGIN
 SELECT id,source_release_id INTO hz,rel FROM core.hazard_events WHERE source_record_id='w5-flood';
 INSERT INTO core.freight_zones(source_release_id,source_record_id,name,geom)
 VALUES (rel,'w7-a','A',ST_GeomFromText('MULTIPOLYGON(((0 0,1 0,1 1,0 1,0 0)))',4326)) RETURNING id INTO z1;
 INSERT INTO core.freight_zones(source_release_id,source_record_id,name,geom)
 VALUES (rel,'w7-b','B',ST_GeomFromText('MULTIPOLYGON(((1 0,2 0,2 1,1 1,1 0)))',4326)) RETURNING id INTO z2;
 INSERT INTO core.freight_zones(source_release_id,source_record_id,name,geom)
 VALUES (rel,'w7-c','No route',ST_GeomFromText('MULTIPOLYGON(((2 0,3 0,3 1,2 1,2 0)))',4326)) RETURNING id INTO z3;
 INSERT INTO core.road_nodes(id,network_release_id,graph_version,source_record_id,geom)
 SELECT i,rel,v,i::text,ST_SetSRID(ST_MakePoint(i*0.4,1),4326)
 FROM generate_series(1,3) i CROSS JOIN (VALUES ('w7'),('other')) g(v);
 INSERT INTO core.road_edges(id,network_release_id,graph_version,source_record_id,from_node_id,to_node_id,road_class,length_m,geom)
 SELECT i,rel,v,i::text,i,i+1,'test',100,ST_GeomFromText('LINESTRING(0.5 1,1.5 1)',4326)
 FROM generate_series(1,2) i CROSS JOIN (VALUES ('w7'),('other')) g(v);
 INSERT INTO core.zone_connectors(zone_id,network_release_id,graph_version,road_node_id,method,connector_distance_m,status,validated)
 VALUES(z1,rel,'w7',1,'manual',0,'resolved',true) RETURNING id INTO c1;
 INSERT INTO core.zone_connectors(zone_id,network_release_id,graph_version,road_node_id,method,connector_distance_m,status,validated)
 VALUES(z2,rel,'w7',3,'manual',0,'resolved',true) RETURNING id INTO c2;
 INSERT INTO analytics.od_route_assignments(origin_zone_id,destination_zone_id,network_release_id,graph_version,
 origin_connector_id,destination_connector_id,assignment_version,status,distance_m)
 VALUES(z1,z2,rel,'w7',c1,c2,'baseline-v1','ok',200) RETURNING id INTO a;
 INSERT INTO analytics.od_route_edges VALUES(a,0,1,rel,'w7'),(a,1,2,rel,'w7');
 SET CONSTRAINTS ALL IMMEDIATE;
 INSERT INTO core.freight_flows(source_release_id,source_record_id,origin_zone_id,destination_zone_id,commodity_id,
 transport_mode_id,period_start,period_end,tonnage)
 SELECT rel,v.record,z1,v.dest,c.id,m.id,'2026-01-01','2027-01-01',v.tons
 FROM (VALUES('w7-flow-1',z2,100),('w7-flow-2',z2,50),('w7-missing',z3,25)) v(record,dest,tons)
 CROSS JOIN core.commodities c CROSS JOIN core.transport_modes m WHERE c.code='w2-test' AND m.code='road';
 run:=analytics.refresh_impacts(hz,rel,'w7','w7-impact','intersects',0);
 SELECT * INTO STRICT x FROM analytics.freight_exposure(run,rel,'baseline-v1','2026-01-01','2027-01-01');
 IF x.total_flows<>3 OR x.assigned_flows<>2 OR x.exposed_flows<>2 OR x.exposed_tonnage<>150 OR x.total_tonnage<>175 THEN
 RAISE EXCEPTION 'Exposure duplicated flows or lost coverage: %',x; END IF;
 REFRESH MATERIALIZED VIEW analytics.mv_edge_freight_load;
 IF (SELECT count(*) FROM analytics.mv_edge_freight_load WHERE tonnage=150 AND flow_count=2)<>2 THEN RAISE EXCEPTION 'Wrong edge load'; END IF;
 -- Another assignment version is not counted unless explicitly selected.
 INSERT INTO analytics.od_route_assignments(origin_zone_id,destination_zone_id,network_release_id,graph_version,
 origin_connector_id,destination_connector_id,assignment_version,status,distance_m)
 VALUES(z1,z2,rel,'w7',c1,c2,'failed-v2','unreachable',NULL);
 SELECT * INTO STRICT x FROM analytics.freight_exposure(run,rel,'failed-v2','2026-01-01','2027-01-01');
 IF x.assigned_flows<>0 OR x.exposed_flows<>0 THEN RAISE EXCEPTION 'Failed version leaked into exposure'; END IF;
 SELECT count(*) INTO n FROM analytics.freight_exposure(run,rel,'baseline-v1','2025-01-01','2026-01-01');
 IF n<>0 THEN RAISE EXCEPTION 'Period isolation broken'; END IF;
 run:=analytics.refresh_impacts(hz,rel,'other','other-impact','intersects',0);
 SELECT * INTO STRICT x FROM analytics.freight_exposure(run,rel,'baseline-v1','2026-01-01','2027-01-01');
 IF x.assigned_flows<>0 OR x.exposed_flows<>0 THEN RAISE EXCEPTION 'Snapshot isolation broken'; END IF;
 -- Existing routes cannot be edited, even into another valid path.
 BEGIN
  UPDATE analytics.od_route_edges SET sequence_no=3 WHERE assignment_id=a AND sequence_no=1;
  RAISE EXCEPTION 'Gap accepted';
 EXCEPTION WHEN raise_exception THEN IF SQLERRM<>'Saved route edges are immutable; create a new assignment version' THEN RAISE; END IF; END;
 BEGIN
  UPDATE analytics.od_route_assignments SET distance_m=123 WHERE id=a;
  RAISE EXCEPTION 'Wrong length accepted';
 EXCEPTION WHEN raise_exception THEN IF SQLERRM<>'Saved assignment is immutable; create a new assignment version' THEN RAISE; END IF; END;
 BEGIN
  UPDATE analytics.od_route_edges SET edge_id=2 WHERE assignment_id=a AND sequence_no=0;
  RAISE EXCEPTION 'Disconnected path accepted';
 EXCEPTION WHEN raise_exception THEN IF SQLERRM<>'Saved route edges are immutable; create a new assignment version' THEN RAISE; END IF; END;
 BEGIN
  UPDATE core.zone_connectors SET validated=false WHERE id=c1;
  RAISE EXCEPTION 'Connector mutation accepted';
 EXCEPTION WHEN raise_exception THEN IF SQLERRM<>'Graph snapshot is sealed; create a new graph version' THEN RAISE; END IF; END;
 -- A completed zero-hit run is distinct from missing route coverage.
 UPDATE core.hazard_geometries SET geom=ST_Translate(geom,20,0) WHERE hazard_id=hz;
 run:=analytics.refresh_impacts(hz,rel,'w7','w7-impact','intersects',0);
 SELECT * INTO STRICT x FROM analytics.freight_exposure(run,rel,'baseline-v1','2026-01-01','2027-01-01');
 IF x.assigned_flows<>2 OR x.exposed_flows<>0 THEN RAISE EXCEPTION 'Zero-hit run misrepresented'; END IF;
END $$;
SELECT 'PASS W7: deduplication, coverage, versions, periods, snapshots, directed paths, immutability, zero hits';
ROLLBACK;

-- Synthetic fixture for transactional native integration tests only.
DO $$
DECLARE s bigint; r bigint; z1 bigint; z2 bigint; commodity bigint; h bigint; t bigint;
BEGIN
 INSERT INTO meta.data_sources(code,name) VALUES('w7-native-test','W7 synthetic native test') RETURNING id INTO s;
 INSERT INTO meta.dataset_releases(source_id,provenance_kind,upstream_version,synthetic_key,spatial_scope,temporal_scope,schema_version)
 VALUES(s,'synthetic','w7','w7-native-test','test','2026','v1') RETURNING id INTO r;
 INSERT INTO core.commodities(code,name) VALUES('w7-native','Native test commodity') RETURNING id INTO commodity;
 INSERT INTO core.freight_zones(source_release_id,source_record_id,name,geom)
 VALUES(r,'a','A',ST_GeomFromText('MULTIPOLYGON(((0 0,1 0,1 1,0 1,0 0)))',4326)) RETURNING id INTO z1;
 INSERT INTO core.freight_zones(source_release_id,source_record_id,name,geom)
 VALUES(r,'b','B',ST_GeomFromText('MULTIPOLYGON(((1 0,2 0,2 1,1 1,1 0)))',4326)) RETURNING id INTO z2;
 INSERT INTO core.road_nodes(id,network_release_id,graph_version,source_record_id,geom)
 SELECT i,r,'w7-native',i::text,ST_SetSRID(ST_MakePoint(i*.4,1),4326) FROM generate_series(1,3) i;
 INSERT INTO core.road_edges(id,network_release_id,graph_version,source_record_id,from_node_id,to_node_id,road_class,length_m,geom)
 SELECT i,r,'w7-native',i::text,i,i+1,'test',100,ST_GeomFromText('LINESTRING(0.5 1,1.5 1)',4326) FROM generate_series(1,2) i;
 INSERT INTO core.zone_connectors(zone_id,network_release_id,graph_version,road_node_id,method,connector_distance_m,status,validated)
 VALUES(z1,r,'w7-native',1,'manual',0,'resolved',true),(z2,r,'w7-native',3,'manual',0,'resolved',true);
 INSERT INTO core.freight_flows(source_release_id,source_record_id,origin_zone_id,destination_zone_id,commodity_id,transport_mode_id,period_start,period_end,tonnage)
 SELECT r,v.record,z1,z2,commodity,m.id,'2026-01-01','2027-01-01',v.tons
 FROM (VALUES('a',100),('b',50)) v(record,tons) CROSS JOIN core.transport_modes m WHERE m.code='road';
 INSERT INTO core.hazard_types(code,name) VALUES('w7_native','Synthetic test') RETURNING id INTO t;
 INSERT INTO core.hazard_events(source_release_id,source_record_id,hazard_type_id,start_at,end_at)
 VALUES(r,'w7-native',t,'2026-06-01T00:00Z','2026-06-02T00:00Z') RETURNING id INTO h;
 INSERT INTO core.hazard_geometries(hazard_id,geometry_key,source_release_id,geom,geometry_method,confidence)
 VALUES(h,'test',r,ST_GeomFromText('MULTIPOLYGON(((0 0,2 0,2 2,0 2,0 0)))',4326),'fixture',1);
 PERFORM analytics.refresh_impacts(h,r,'w7-native','native-v1','intersects',0);
END $$;

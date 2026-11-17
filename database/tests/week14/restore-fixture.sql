INSERT INTO analytics.od_route_assignments(origin_zone_id,destination_zone_id,
    network_release_id,graph_version,origin_connector_id,destination_connector_id,
    assignment_version,status,distance_m)
SELECT a.zone_id,b.zone_id,a.network_release_id,a.graph_version,a.id,b.id,'w14-v1','ok',200
FROM core.zone_connectors a JOIN core.zone_connectors b
ON b.network_release_id=a.network_release_id AND b.graph_version=a.graph_version
WHERE a.road_node_id=1 AND b.road_node_id=3 AND a.graph_version='w7-native';
INSERT INTO analytics.od_route_edges(assignment_id,sequence_no,edge_id,network_release_id,graph_version)
SELECT a.id,e.id-1,e.id,a.network_release_id,a.graph_version
FROM analytics.od_route_assignments a JOIN core.road_edges e
ON e.network_release_id=a.network_release_id AND e.graph_version=a.graph_version
WHERE a.graph_version='w7-native';
SET CONSTRAINTS ALL IMMEDIATE;
REFRESH MATERIALIZED VIEW analytics.mv_edge_freight_load;
INSERT INTO analytics.scenarios(id,name,data_pack,graph_version,network_release_id)
SELECT '00000000-0000-4000-8000-000000000014','W14 DB fixture','dev-mini',graph_version,
network_release_id FROM core.road_edges WHERE id=1 AND graph_version='w7-native';
INSERT INTO analytics.scenario_edge_overrides(scenario_id,edge_id,blocked)
VALUES ('00000000-0000-4000-8000-000000000014',1,true);
UPDATE analytics.scenarios SET published=true WHERE id='00000000-0000-4000-8000-000000000014';
INSERT INTO analytics.scenario_results(id,scenario_id,status,graph_version,risk_version,request,response)
VALUES ('00000000-0000-4000-8000-000000000015','00000000-0000-4000-8000-000000000014',
'unreachable','w7-native','fixture-only','{"fixture":true}',
'{"fixture":true,"status":"unreachable"}');

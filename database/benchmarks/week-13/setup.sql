CREATE TEMP TABLE w13_roads (LIKE core.road_edges INCLUDING ALL);
INSERT INTO w13_roads(id,network_release_id,graph_version,source_record_id,from_node_id,to_node_id,road_class,length_m,geom)
SELECT i,1,'w13-' || (i % 5),i::text,i,i+1,'primary',100,
       ST_MakeLine(ST_SetSRID(ST_MakePoint(4+(i%1000)*0.001,50+(i/1000)*0.001),4326),
                   ST_SetSRID(ST_MakePoint(4+(i%1000)*0.001+0.0005,50+(i/1000)*0.001),4326))
FROM generate_series(1,100000) i;
CREATE TEMP TABLE w13_freight (LIKE core.freight_flows INCLUDING ALL);
INSERT INTO w13_freight(source_release_id,source_record_id,origin_zone_id,destination_zone_id,
    commodity_id,transport_mode_id,period_start,period_end,tonnage,monetary_value,currency_code,price_basis)
SELECT 1+i%10,i::text,1+i%200,201+i%200,1+i%7,1,'2026-01-01','2027-01-01',
    i%1000,CASE WHEN i%3=0 THEN NULL ELSE i%1000*10 END,
    CASE WHEN i%3=0 THEN NULL WHEN i%2=0 THEN 'USD' ELSE 'EUR' END,
    CASE WHEN i%3=0 THEN NULL ELSE 'current' END
FROM generate_series(1,100000) i;
ANALYZE w13_roads;
ANALYZE w13_freight;

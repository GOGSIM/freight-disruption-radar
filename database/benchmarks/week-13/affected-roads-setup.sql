CREATE TEMP TABLE w13_hazards (LIKE core.hazard_geometries INCLUDING ALL);
INSERT INTO w13_hazards(hazard_id,geometry_key,source_release_id,geom,geometry_method,confidence)
VALUES
(1,'single',1,ST_SetSRID(ST_MakePoint(4.5,50.005),4326),'fixture',1),
(2,'a',1,ST_MakeEnvelope(4.499,50.004,4.501,50.006,4326),'fixture',1),
(2,'b',1,ST_MakeEnvelope(4.4995,50.0045,4.5015,50.0065,4326),'fixture',1),
(2,'c',1,ST_MakeEnvelope(4.5,50.005,4.502,50.007,4326),'fixture',1);

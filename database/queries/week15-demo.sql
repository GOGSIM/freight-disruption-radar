BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY;

SELECT version_num FROM public.alembic_version;

SELECT s.code,r.id,r.provenance_kind,r.upstream_version,r.synthetic_key,
       r.spatial_scope,r.temporal_scope,r.sha256
FROM meta.dataset_releases r JOIN meta.data_sources s ON s.id=r.source_id
ORDER BY s.code,r.id;

SELECT network_release_id,graph_version,count(*) AS directed_edges,
       sum(length_m) AS directed_length_m
FROM core.road_edges
GROUP BY network_release_id,graph_version
ORDER BY network_release_id,graph_version;

SELECT source_release_id,period_start,period_end,commodity_id,transport_mode_id,
       currency_code,price_basis,count(*) AS flows,sum(tonnage) AS tonnes,
       sum(monetary_value) AS known_value,count(monetary_value) AS valued_flows
FROM core.freight_flows
GROUP BY source_release_id,period_start,period_end,commodity_id,transport_mode_id,
         currency_code,price_basis
ORDER BY source_release_id,period_start,period_end,commodity_id,transport_mode_id,
         currency_code,price_basis;

SELECT h.id AS hazard_id,h.source_release_id,h.source_record_id,
       count(g.id) AS geometries,h.severity
FROM core.hazard_events h LEFT JOIN core.hazard_geometries g ON g.hazard_id=h.id
GROUP BY h.id ORDER BY h.id;

SELECT r.id AS run_id,r.hazard_id,r.network_release_id,r.graph_version,
       r.impact_version,r.method,r.buffer_m,count(i.edge_id) AS affected_edges,
       sum(i.full_edge_length_m) AS full_directed_length_m
FROM analytics.impact_runs r LEFT JOIN analytics.hazard_road_impacts i ON i.run_id=r.id
GROUP BY r.id ORDER BY r.id;

SELECT edge_id,network_release_id,graph_version,assignment_version,
       freight_release_id,period_start,period_end,commodity_id,flow_count,tonnage
FROM analytics.mv_edge_freight_load
ORDER BY network_release_id,graph_version,assignment_version,freight_release_id,
         period_start,period_end,commodity_id,edge_id;

SELECT s.id,s.name,s.data_pack,s.graph_version,s.published,
       r.id AS result_id,r.status,r.risk_version
FROM analytics.scenarios s LEFT JOIN analytics.scenario_results r ON r.scenario_id=s.id
ORDER BY s.id,r.id;

SELECT m.model_version,m.feature_schema_version,m.calibration_version,
       b.batch_fingerprint,b.graph_version,b.hazard_id,b.impact_version,
       count(p.edge_id) AS predictions,min(p.probability) AS min_probability,
       max(p.probability) AS max_probability
FROM ml.models m LEFT JOIN ml.prediction_batches b ON b.model_version=m.model_version
LEFT JOIN ml.risk_predictions p ON p.batch_fingerprint=b.batch_fingerprint
GROUP BY m.model_version,b.batch_fingerprint ORDER BY m.model_version,b.batch_fingerprint;

COMMIT;

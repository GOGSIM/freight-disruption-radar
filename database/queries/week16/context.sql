SELECT r.id AS run_id,r.hazard_id,r.network_release_id,r.graph_version,
       r.method,r.buffer_m,f.id AS freight_release_id,
       'dev-mini-shortest-v1'::text AS assignment_version,
       '2026-01-01'::date AS period_start,'2027-01-01'::date AS period_end
FROM analytics.impact_runs r
JOIN core.hazard_events h ON h.id=r.hazard_id
JOIN meta.dataset_releases f ON f.synthetic_key='dev-mini-freight-v2'
JOIN meta.data_sources s ON s.id=f.source_id AND s.code='dev-mini-freight'
WHERE r.graph_version='dev-mini-v1' AND r.impact_version='intersects-v1'
  AND h.source_record_id='dev-mini:noaa:NWS-2026-09-15-HOU-FLOOD'
ORDER BY r.id;

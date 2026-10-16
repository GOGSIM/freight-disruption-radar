-- Install reference calculation only into the existing local learning DB.
\set ON_ERROR_STOP on
\pset pager off
BEGIN;
DO $$ BEGIN
    IF current_database() <> 'freight_w6' THEN
        RAISE EXCEPTION 'This learning installer requires freight_w6';
    END IF;
END $$;
\ir database/queries/affected_roads.sql

CREATE TEMP TABLE w6_selected_event ON COMMIT DROP AS
SELECT h.id AS hazard_id, r.id AS network_release_id
FROM meta.data_sources s
JOIN meta.dataset_releases r ON r.source_id=s.id
JOIN core.hazard_events h ON h.source_release_id=r.id
WHERE s.code='w6-learning-demo' AND r.provenance_kind='synthetic'
    AND r.upstream_version='v1' AND r.synthetic_key='w6-learning-demo-v1'
    AND h.source_record_id='demo-flood-1';
DO $$ BEGIN
    IF (SELECT COUNT(*) FROM w6_selected_event) <> 1 THEN
        RAISE EXCEPTION 'Expected exactly one event from w6_learning_demo.sql';
    END IF;
END $$;

-- Both results use the same function; only the method and radius change.
SELECT settings.method, settings.radius_m,
    COUNT(roads.edge_id) AS affected_edges,
    ROUND(COALESCE(SUM(roads.full_edge_length_m),0)::numeric,2) AS affected_length_m
FROM w6_selected_event selected
CROSS JOIN (VALUES ('intersects',0::double precision),('dwithin',1200::double precision))
    AS settings(method,radius_m)
LEFT JOIN LATERAL analytics.affected_roads(selected.hazard_id,selected.network_release_id,
    'w6-learning-v1',settings.method,settings.radius_m) roads ON true
GROUP BY settings.method,settings.radius_m
ORDER BY settings.radius_m;
COMMIT;

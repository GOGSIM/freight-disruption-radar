-- Учебный прототип W6 для freight_w6, не production-миграция.
-- В этом уроке поддерживается только фиксированный метод intersects-v1.
\set ON_ERROR_STOP on
\pset pager off
BEGIN;
DO $$ BEGIN
    IF current_database() <> 'freight_w6' THEN
        RAISE EXCEPTION 'Run only in the local learning database freight_w6';
    END IF;
END $$;

CREATE SCHEMA IF NOT EXISTS analytics;
CREATE TABLE IF NOT EXISTS analytics.hazard_road_impacts (
    hazard_id bigint NOT NULL REFERENCES core.hazard_events(id),
    edge_id bigint NOT NULL REFERENCES core.road_edges(id),
    impact_version text NOT NULL,
    method text NOT NULL,
    buffer_m double precision NOT NULL,
    computed_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (hazard_id, edge_id, impact_version),
    CONSTRAINT ck_learning_impact_method CHECK (
        impact_version = 'w6-learning-intersects-v1'
        AND method = 'intersects' AND buffer_m = 0
    )
);
CREATE INDEX IF NOT EXISTS ix_hazard_road_impacts_edge
    ON analytics.hazard_road_impacts(edge_id);

-- Отбираем только релиз и версию графа нашего учебного примера.
CREATE TEMP VIEW w6_expected_impacts AS
SELECT h.id AS hazard_id, e.id AS edge_id
FROM meta.data_sources s
JOIN meta.dataset_releases r ON r.source_id=s.id
JOIN core.hazard_events h ON h.source_release_id=r.id
JOIN core.road_edges e ON e.network_release_id=r.id
WHERE s.code='w6-learning-demo'
    AND r.provenance_kind='synthetic' AND r.upstream_version='v1'
    AND r.synthetic_key='w6-learning-demo-v1'
    AND h.source_record_id='demo-flood-1'
    AND e.graph_version='w6-learning-v1'
    AND EXISTS (
        SELECT 1 FROM core.hazard_geometries g
        WHERE g.hazard_id=h.id AND ST_Intersects(e.geom,g.geom)
    );

DO $$ BEGIN
    IF (SELECT COUNT(*) FROM w6_expected_impacts) <> 1 THEN
        RAISE EXCEPTION 'Expected one demo impact. Check w6_learning_demo.sql first';
    END IF;
END $$;

INSERT INTO analytics.hazard_road_impacts
    (hazard_id, edge_id, impact_version, method, buffer_m)
SELECT hazard_id, edge_id, 'w6-learning-intersects-v1', 'intersects', 0
FROM w6_expected_impacts
ON CONFLICT (hazard_id, edge_id, impact_version) DO NOTHING;

SELECT h.source_record_id AS event, e.source_record_id AS road,
    i.method, i.impact_version, ROUND(e.length_m::numeric,2) AS full_edge_length_m
FROM analytics.hazard_road_impacts i
JOIN w6_expected_impacts expected USING (hazard_id,edge_id)
JOIN core.hazard_events h ON h.id=i.hazard_id
JOIN core.road_edges e ON e.id=i.edge_id
WHERE i.impact_version='w6-learning-intersects-v1';

DROP VIEW w6_expected_impacts;
COMMIT;

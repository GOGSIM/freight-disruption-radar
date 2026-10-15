-- Local learning upgrade. Shared databases must use reviewed Alembic migrations.
\set ON_ERROR_STOP on
\pset pager off
BEGIN;
DO $$ BEGIN
    IF current_database() <> 'freight_w6' THEN
        RAISE EXCEPTION 'This script requires the local freight_w6 database';
    END IF;
END $$;

-- A version has exactly one method and radius. Composite FK protects the copy
-- of these parameters stored in each impact record.
CREATE TABLE IF NOT EXISTS analytics.impact_methods (
    impact_version text PRIMARY KEY CHECK (btrim(impact_version) <> ''),
    method text NOT NULL CHECK (method IN ('intersects','dwithin')),
    buffer_m double precision NOT NULL CHECK (
        buffer_m >= 0 AND buffer_m < 'Infinity'::double precision
        AND (method <> 'intersects' OR buffer_m=0)),
    UNIQUE (impact_version,method,buffer_m)
);
INSERT INTO analytics.impact_methods(impact_version,method,buffer_m)
VALUES ('w6-learning-intersects-v1','intersects',0),
       ('w6-learning-dwithin-1200-v1','dwithin',1200)
ON CONFLICT (impact_version) DO NOTHING;

DO $$ BEGIN
    IF NOT EXISTS (SELECT 1 FROM analytics.impact_methods
        WHERE impact_version='w6-learning-intersects-v1' AND method='intersects' AND buffer_m=0)
        OR NOT EXISTS (SELECT 1 FROM analytics.impact_methods
        WHERE impact_version='w6-learning-dwithin-1200-v1' AND method='dwithin' AND buffer_m=1200)
    THEN RAISE EXCEPTION 'Existing method versions have incompatible parameters';
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint
        WHERE conrelid='analytics.hazard_road_impacts'::regclass
            AND conname='fk_impacts_method_version') THEN
        ALTER TABLE analytics.hazard_road_impacts
            ADD CONSTRAINT fk_impacts_method_version
            FOREIGN KEY (impact_version,method,buffer_m)
            REFERENCES analytics.impact_methods(impact_version,method,buffer_m);
    END IF;
END $$;
-- Replace the old single-method restriction only after the new FK is valid.
ALTER TABLE analytics.hazard_road_impacts
    DROP CONSTRAINT IF EXISTS ck_learning_impact_method;

CREATE TEMP TABLE w6_target ON COMMIT DROP AS
SELECT h.id AS hazard_id,r.id AS network_release_id
FROM meta.data_sources s
JOIN meta.dataset_releases r ON r.source_id=s.id
JOIN core.hazard_events h ON h.source_release_id=r.id
WHERE s.code='w6-learning-demo' AND r.provenance_kind='synthetic'
    AND r.upstream_version='v1' AND r.synthetic_key='w6-learning-demo-v1'
    AND h.source_record_id='demo-flood-1';
DO $$ BEGIN
    IF (SELECT COUNT(*) FROM w6_target) <> 1 THEN
        RAISE EXCEPTION 'Expected one learning event; run the learning demo first';
    END IF;
END $$;

CREATE TEMP TABLE w6_calculated ON COMMIT DROP AS
SELECT t.hazard_id,a.edge_id,m.impact_version,m.method,m.buffer_m
FROM w6_target t
CROSS JOIN analytics.impact_methods m
CROSS JOIN LATERAL analytics.affected_roads(
    t.hazard_id,t.network_release_id,'w6-learning-v1',m.method,m.buffer_m) a
WHERE m.impact_version IN ('w6-learning-intersects-v1','w6-learning-dwithin-1200-v1');
DO $$ BEGIN
    IF (SELECT COUNT(*) FROM w6_calculated WHERE method='intersects') <> 1
        OR (SELECT COUNT(*) FROM w6_calculated WHERE method='dwithin') <> 2 THEN
        RAISE EXCEPTION 'Learning fixture differs from expected 1/2 edges; transaction cancelled';
    END IF;
END $$;

-- Refresh only these two versions, this demo event and this graph snapshot.
DELETE FROM analytics.hazard_road_impacts i
USING w6_target t,core.road_edges e
WHERE i.hazard_id=t.hazard_id AND i.edge_id=e.id
    AND e.network_release_id=t.network_release_id AND e.graph_version='w6-learning-v1'
    AND i.impact_version IN ('w6-learning-intersects-v1','w6-learning-dwithin-1200-v1')
    AND NOT EXISTS (SELECT 1 FROM w6_calculated c
        WHERE c.hazard_id=i.hazard_id AND c.edge_id=i.edge_id AND c.impact_version=i.impact_version);

INSERT INTO analytics.hazard_road_impacts(hazard_id,edge_id,impact_version,method,buffer_m)
SELECT hazard_id,edge_id,impact_version,method,buffer_m FROM w6_calculated
ON CONFLICT (hazard_id,edge_id,impact_version)
DO UPDATE SET computed_at=CURRENT_TIMESTAMP;

SELECT i.method,i.buffer_m,COUNT(*) AS saved_edges,
    ROUND(SUM(e.length_m)::numeric,2) AS full_length_m
FROM analytics.hazard_road_impacts i
JOIN w6_target t ON t.hazard_id=i.hazard_id
JOIN core.road_edges e ON e.id=i.edge_id AND e.network_release_id=t.network_release_id
WHERE e.graph_version='w6-learning-v1'
    AND i.impact_version IN ('w6-learning-intersects-v1','w6-learning-dwithin-1200-v1')
GROUP BY i.impact_version,i.method,i.buffer_m
ORDER BY i.buffer_m;
COMMIT;

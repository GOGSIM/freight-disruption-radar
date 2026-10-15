"""Install versioned spatial impacts and atomic recalculation."""
from alembic import op
revision = "202610150001"
down_revision = "202610140001"
branch_labels = None
depends_on = None
DDL = r"""
CREATE SCHEMA IF NOT EXISTS analytics;
CREATE TABLE analytics.impact_runs (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 hazard_id bigint NOT NULL REFERENCES core.hazard_events(id),
 network_release_id bigint NOT NULL REFERENCES meta.dataset_releases(id),
 graph_version text NOT NULL CHECK (btrim(graph_version) <> ''),
 impact_version text NOT NULL CHECK (btrim(impact_version) <> ''),
 method text NOT NULL CHECK (method IN ('intersects','dwithin')),
 buffer_m double precision NOT NULL CHECK (buffer_m >= 0 AND buffer_m < 'Infinity'::double precision),
 computed_at timestamptz NOT NULL DEFAULT now(),
 CHECK (method <> 'intersects' OR buffer_m = 0),
 UNIQUE (hazard_id, network_release_id, graph_version, impact_version),
 UNIQUE (id, network_release_id, graph_version)
);
CREATE TABLE analytics.hazard_road_impacts (
 run_id bigint NOT NULL,
 edge_id bigint NOT NULL,
 network_release_id bigint NOT NULL,
 graph_version text NOT NULL,
 full_edge_length_m double precision NOT NULL CHECK (full_edge_length_m > 0 AND full_edge_length_m < 'Infinity'::double precision),
 distance_m double precision NOT NULL CHECK (distance_m >= 0 AND distance_m < 'Infinity'::double precision),
 PRIMARY KEY (run_id, edge_id),
 FOREIGN KEY (run_id, network_release_id, graph_version)
   REFERENCES analytics.impact_runs(id, network_release_id, graph_version) ON DELETE CASCADE,
 FOREIGN KEY (edge_id, network_release_id, graph_version)
   REFERENCES core.road_edges(id, network_release_id, graph_version)
);
CREATE INDEX ix_impacts_edge ON analytics.hazard_road_impacts(edge_id, network_release_id, graph_version);
-- W6 reference function for participant #3 migration review.
-- Requires W4 roads and W5 hazards. Installation belongs in Alembic for shared DBs.
CREATE SCHEMA IF NOT EXISTS analytics;

CREATE OR REPLACE FUNCTION analytics.affected_roads(
    p_hazard_id bigint,
    p_network_release_id bigint,
    p_graph_version text,
    p_method text,
    p_buffer_m double precision DEFAULT 0
)
RETURNS TABLE (
    edge_id bigint,
    road_name text,
    full_edge_length_m double precision,
    distance_m double precision
)
LANGUAGE plpgsql STABLE AS $$
BEGIN
    IF p_hazard_id IS NULL OR p_network_release_id IS NULL
        OR p_graph_version IS NULL OR btrim(p_graph_version) = '' THEN
        RAISE EXCEPTION 'Event, network release and graph version are required';
    END IF;
    IF p_method IS NULL OR p_method NOT IN ('intersects','dwithin') THEN
        RAISE EXCEPTION 'Method must be intersects or dwithin';
    END IF;
    IF p_buffer_m IS NULL OR NOT (p_buffer_m >= 0 AND p_buffer_m < 'Infinity'::double precision)
        OR (p_method='intersects' AND p_buffer_m <> 0) THEN
        RAISE EXCEPTION 'Radius must be finite and nonnegative; intersects requires zero';
    END IF;
    IF NOT EXISTS (SELECT 1 FROM core.hazard_events WHERE id=p_hazard_id) THEN
        RAISE EXCEPTION 'Unknown hazard event: %', p_hazard_id;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM core.hazard_geometries WHERE hazard_id=p_hazard_id) THEN
        RAISE EXCEPTION 'Event has no geometry; exposure cannot be calculated';
    END IF;
    IF NOT EXISTS (SELECT 1 FROM core.road_nodes
        WHERE network_release_id=p_network_release_id AND graph_version=p_graph_version) THEN
        RAISE EXCEPTION 'Unknown or empty graph snapshot';
    END IF;

    -- EXISTS prevents duplicate roads when multiple event geometries overlap them.
    -- Full directed-edge length is distinct from length inside the hazard footprint.
    RETURN QUERY
    SELECT e.id, e.source_record_id, e.length_m,
        (SELECT MIN(ST_Distance(e.geom::geography,g.geom::geography))
         FROM core.hazard_geometries g WHERE g.hazard_id=p_hazard_id)
    FROM core.road_edges e
    WHERE e.network_release_id=p_network_release_id AND e.graph_version=p_graph_version
        AND EXISTS (
            SELECT 1 FROM core.hazard_geometries g
            WHERE g.hazard_id=p_hazard_id AND
                CASE p_method
                    WHEN 'intersects' THEN ST_Intersects(e.geom,g.geom)
                    WHEN 'dwithin' THEN ST_DWithin(e.geom::geography,g.geom::geography,p_buffer_m)
                END
        )
    ORDER BY e.id;
END;
$$;

CREATE FUNCTION analytics.refresh_impacts(
 p_hazard_id bigint, p_network_release_id bigint, p_graph_version text,
 p_impact_version text, p_method text, p_buffer_m double precision DEFAULT 0
) RETURNS bigint LANGUAGE plpgsql AS $$
DECLARE run_v bigint; method_v text; buffer_v double precision;
BEGIN
 INSERT INTO analytics.impact_runs(hazard_id, network_release_id, graph_version, impact_version, method, buffer_m)
 VALUES (p_hazard_id, p_network_release_id, p_graph_version, p_impact_version, p_method, p_buffer_m)
 ON CONFLICT (hazard_id, network_release_id, graph_version, impact_version) DO NOTHING;
 SELECT id, method, buffer_m INTO STRICT run_v, method_v, buffer_v
 FROM analytics.impact_runs WHERE hazard_id=p_hazard_id AND network_release_id=p_network_release_id
 AND graph_version=p_graph_version AND impact_version=p_impact_version FOR UPDATE;
 IF method_v <> p_method OR buffer_v <> p_buffer_m THEN
   RAISE EXCEPTION 'Use a new impact version when changing method or radius';
 END IF;
 DELETE FROM analytics.hazard_road_impacts WHERE run_id=run_v;
 INSERT INTO analytics.hazard_road_impacts
 SELECT run_v, a.edge_id, p_network_release_id, p_graph_version, a.full_edge_length_m, a.distance_m
 FROM analytics.affected_roads(p_hazard_id,p_network_release_id,p_graph_version,p_method,p_buffer_m) a;
 UPDATE analytics.impact_runs SET computed_at=clock_timestamp() WHERE id=run_v;
 RETURN run_v;
END;
$$;
"""
def upgrade():
    op.execute(DDL)
def downgrade():
    op.execute("DROP FUNCTION analytics.refresh_impacts(bigint,bigint,text,text,text,double precision)")
    op.execute("DROP FUNCTION analytics.affected_roads(bigint,bigint,text,text,double precision)")
    op.execute("DROP TABLE analytics.hazard_road_impacts")
    op.execute("DROP TABLE analytics.impact_runs")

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

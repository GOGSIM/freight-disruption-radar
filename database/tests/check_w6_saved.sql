-- Read-only acceptance check for the existing local learning fixture.
\set ON_ERROR_STOP on
\pset pager off
BEGIN READ ONLY;
DO $$
DECLARE
    release_id_v bigint;
    hazard_id_v bigint;
    method_v record;
    expected_count integer;
    saved_count integer;
    calculated_count integer;
    total_length double precision;
BEGIN
    IF current_database() <> 'freight_w6' THEN
        RAISE EXCEPTION 'This check is for the freight_w6 learning database';
    END IF;
    SELECT r.id,h.id INTO STRICT release_id_v,hazard_id_v
    FROM meta.data_sources s
    JOIN meta.dataset_releases r ON r.source_id=s.id
    JOIN core.hazard_events h ON h.source_release_id=r.id
    WHERE s.code='w6-learning-demo' AND r.provenance_kind='synthetic'
        AND r.upstream_version='v1' AND r.synthetic_key='w6-learning-demo-v1'
        AND h.source_record_id='demo-flood-1';

    FOR method_v IN SELECT * FROM (VALUES
        ('w6-learning-intersects-v1','intersects',0::double precision,1),
        ('w6-learning-dwithin-1200-v1','dwithin',1200::double precision,2)
    ) AS methods(version,method,radius,expected) LOOP
        expected_count := method_v.expected;
        IF NOT EXISTS (SELECT 1 FROM analytics.impact_methods
            WHERE impact_version=method_v.version AND method=method_v.method
                AND buffer_m=method_v.radius) THEN
            RAISE EXCEPTION 'Incorrect method registry entry: %',method_v.version;
        END IF;

        SELECT COUNT(*),COALESCE(SUM(e.length_m),0) INTO saved_count,total_length
        FROM analytics.hazard_road_impacts i
        JOIN core.road_edges e ON e.id=i.edge_id
        WHERE i.hazard_id=hazard_id_v AND i.impact_version=method_v.version
            AND e.network_release_id=release_id_v AND e.graph_version='w6-learning-v1';
        SELECT COUNT(*) INTO calculated_count FROM analytics.affected_roads(
            hazard_id_v,release_id_v,'w6-learning-v1',method_v.method,method_v.radius);
        IF saved_count<>expected_count OR calculated_count<>expected_count THEN
            RAISE EXCEPTION 'Count mismatch for %: saved %, calculated %, expected %',
                method_v.version,saved_count,calculated_count,expected_count;
        END IF;
        IF abs(total_length - CASE WHEN expected_count=1 THEN 1113.19 ELSE 2226.39 END)>0.02 THEN
            RAISE EXCEPTION 'Unexpected full edge length for %: %',method_v.version,total_length;
        END IF;

        -- Compare actual edge IDs, not just equal aggregate counts.
        IF EXISTS (
            SELECT 1 FROM analytics.affected_roads(hazard_id_v,release_id_v,
                'w6-learning-v1',method_v.method,method_v.radius) a
            WHERE NOT EXISTS (SELECT 1 FROM analytics.hazard_road_impacts i
                WHERE i.hazard_id=hazard_id_v AND i.edge_id=a.edge_id
                    AND i.impact_version=method_v.version)
        ) THEN RAISE EXCEPTION 'Saved edges differ from calculated edges'; END IF;

        RAISE NOTICE 'PASS: %, % saved edges, matching calculation and length',method_v.method,saved_count;
    END LOOP;
END $$;
SELECT 'PASS: W6 saved results match the learning fixture' AS result;
COMMIT;

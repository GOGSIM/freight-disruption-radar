"""Seal graph snapshots and prevent in-place replacement of OD assignments."""
from alembic import op

revision = "202610220001"
down_revision = "202610200001"
branch_labels = None
depends_on = None

DDL = r"""
-- W7 review fixes. Apply through Alembic after 202610200001.
-- A row per snapshot serializes graph writes against first route publication.
-- ON CONFLICT UPDATE is intentional: unlike an advisory lock plus SELECT, it
-- observes concurrent publication under READ COMMITTED and aborts stale writers
-- under REPEATABLE READ / SERIALIZABLE rather than admitting a stale snapshot.
CREATE TABLE analytics.route_graph_snapshots (
    network_release_id bigint NOT NULL REFERENCES meta.dataset_releases(id),
    graph_version text NOT NULL CHECK (graph_version ~ '[^[:space:]]'),
    sealed boolean NOT NULL DEFAULT false,
    PRIMARY KEY (network_release_id, graph_version)
);
INSERT INTO analytics.route_graph_snapshots(network_release_id, graph_version, sealed)
SELECT network_release_id, graph_version, true
FROM analytics.od_route_assignments GROUP BY network_release_id, graph_version;

CREATE FUNCTION analytics.guard_snapshot_registry() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION 'Snapshot registry entries cannot be deleted';
    END IF;
    IF (OLD.network_release_id, OLD.graph_version) IS DISTINCT FROM
       (NEW.network_release_id, NEW.graph_version) OR (OLD.sealed AND NOT NEW.sealed) THEN
        RAISE EXCEPTION 'A published snapshot cannot be renamed or reopened';
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER snapshot_registry_immutable BEFORE UPDATE OR DELETE
ON analytics.route_graph_snapshots FOR EACH ROW EXECUTE FUNCTION analytics.guard_snapshot_registry();

CREATE FUNCTION analytics.guard_graph_snapshot() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE snapshot record; closed boolean;
BEGIN
    -- Check BOTH sides of a move, ordered to reduce deadlocks across snapshots.
    FOR snapshot IN
        SELECT DISTINCT release_id, version FROM (
            SELECT OLD.network_release_id AS release_id, OLD.graph_version AS version WHERE TG_OP <> 'INSERT'
            UNION ALL
            SELECT NEW.network_release_id, NEW.graph_version WHERE TG_OP <> 'DELETE'
        ) affected ORDER BY release_id, version
    LOOP
        INSERT INTO analytics.route_graph_snapshots AS registry(network_release_id, graph_version)
        VALUES (snapshot.release_id, snapshot.version)
        ON CONFLICT (network_release_id, graph_version)
        DO UPDATE SET sealed = registry.sealed
        RETURNING sealed INTO closed;
        IF closed THEN
            RAISE EXCEPTION 'Graph snapshot is sealed; create a new graph version';
        END IF;
    END LOOP;
    IF TG_OP = 'DELETE' THEN RETURN OLD; END IF;
    RETURN NEW;
END $$;

DROP TRIGGER od_connector_immutable ON core.zone_connectors;
DROP TRIGGER od_edge_immutable ON core.road_edges;
CREATE TRIGGER od_connector_immutable BEFORE INSERT OR UPDATE OR DELETE ON core.zone_connectors
    FOR EACH ROW EXECUTE FUNCTION analytics.guard_graph_snapshot();
CREATE TRIGGER od_edge_immutable BEFORE INSERT OR UPDATE OR DELETE ON core.road_edges
    FOR EACH ROW EXECUTE FUNCTION analytics.guard_graph_snapshot();
CREATE TRIGGER od_node_immutable BEFORE INSERT OR UPDATE OR DELETE ON core.road_nodes
    FOR EACH ROW EXECUTE FUNCTION analytics.guard_graph_snapshot();

-- Legacy rows deliberately keep NULL; only a new row's creating transaction may
-- append its initial path. The trigger sets this value, ignoring caller input.
ALTER TABLE analytics.od_route_assignments ADD COLUMN created_xid xid8;
CREATE FUNCTION analytics.guard_assignment() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP <> 'INSERT' THEN
        RAISE EXCEPTION 'Saved assignment is immutable; create a new assignment version';
    END IF;
    INSERT INTO analytics.route_graph_snapshots AS registry(network_release_id, graph_version, sealed)
    VALUES (NEW.network_release_id, NEW.graph_version, true)
    ON CONFLICT (network_release_id, graph_version) DO UPDATE SET sealed = true;
    NEW.created_xid := pg_current_xact_id();
    RETURN NEW;
END $$;
CREATE TRIGGER od_assignment_immutable BEFORE INSERT OR UPDATE OR DELETE ON analytics.od_route_assignments
    FOR EACH ROW EXECUTE FUNCTION analytics.guard_assignment();

CREATE FUNCTION analytics.guard_assignment_edges() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE creator xid8;
BEGIN
    IF TG_OP <> 'INSERT' THEN
        RAISE EXCEPTION 'Saved route edges are immutable; create a new assignment version';
    END IF;
    SELECT created_xid INTO creator FROM analytics.od_route_assignments WHERE id = NEW.assignment_id;
    IF creator IS DISTINCT FROM pg_current_xact_id() THEN
        RAISE EXCEPTION 'Route edges must be inserted in the assignment creation transaction';
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER od_route_edges_immutable BEFORE INSERT OR UPDATE OR DELETE ON analytics.od_route_edges
    FOR EACH ROW EXECUTE FUNCTION analytics.guard_assignment_edges();

-- TRUNCATE bypasses row triggers, including CASCADE; forbid that path explicitly.
CREATE FUNCTION analytics.reject_route_truncate() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'Versioned routing tables cannot be truncated';
END $$;
CREATE TRIGGER od_no_truncate BEFORE TRUNCATE ON analytics.od_route_assignments
    FOR EACH STATEMENT EXECUTE FUNCTION analytics.reject_route_truncate();
CREATE TRIGGER od_no_truncate BEFORE TRUNCATE ON analytics.od_route_edges
    FOR EACH STATEMENT EXECUTE FUNCTION analytics.reject_route_truncate();
CREATE TRIGGER od_no_truncate BEFORE TRUNCATE ON analytics.route_graph_snapshots
    FOR EACH STATEMENT EXECUTE FUNCTION analytics.reject_route_truncate();
CREATE TRIGGER od_no_truncate BEFORE TRUNCATE ON core.road_nodes
    FOR EACH STATEMENT EXECUTE FUNCTION analytics.reject_route_truncate();
CREATE TRIGGER od_no_truncate BEFORE TRUNCATE ON core.road_edges
    FOR EACH STATEMENT EXECUTE FUNCTION analytics.reject_route_truncate();
CREATE TRIGGER od_no_truncate BEFORE TRUNCATE ON core.zone_connectors
    FOR EACH STATEMENT EXECUTE FUNCTION analytics.reject_route_truncate();
"""


def upgrade():
    # Block writers until the backfill and all guards become visible together.
    # Same graph-before-assignment ordering as assign_od_routes.py.
    op.execute("LOCK TABLE core.road_nodes, core.road_edges, core.zone_connectors, "
               "analytics.od_route_assignments, analytics.od_route_edges IN ACCESS EXCLUSIVE MODE")
    op.execute(DDL)


def downgrade():
    op.execute("""
    DROP TRIGGER od_no_truncate ON analytics.od_route_assignments;
    DROP TRIGGER od_no_truncate ON analytics.od_route_edges;
    DROP TRIGGER od_no_truncate ON analytics.route_graph_snapshots;
    DROP TRIGGER od_no_truncate ON core.road_nodes;
    DROP TRIGGER od_no_truncate ON core.road_edges;
    DROP TRIGGER od_no_truncate ON core.zone_connectors;
    DROP FUNCTION analytics.reject_route_truncate();
    DROP TRIGGER od_route_edges_immutable ON analytics.od_route_edges;
    DROP FUNCTION analytics.guard_assignment_edges();
    DROP TRIGGER od_assignment_immutable ON analytics.od_route_assignments;
    DROP FUNCTION analytics.guard_assignment();
    ALTER TABLE analytics.od_route_assignments DROP COLUMN created_xid;
    DROP TRIGGER od_node_immutable ON core.road_nodes;
    DROP TRIGGER od_edge_immutable ON core.road_edges;
    DROP TRIGGER od_connector_immutable ON core.zone_connectors;
    DROP FUNCTION analytics.guard_graph_snapshot();
    DROP TABLE analytics.route_graph_snapshots;
    DROP FUNCTION analytics.guard_snapshot_registry();
    CREATE TRIGGER od_connector_immutable BEFORE UPDATE ON core.zone_connectors
        FOR EACH ROW EXECUTE FUNCTION analytics.protect_route_inputs();
    CREATE TRIGGER od_edge_immutable BEFORE UPDATE ON core.road_edges
        FOR EACH ROW EXECUTE FUNCTION analytics.protect_route_inputs();
    """)

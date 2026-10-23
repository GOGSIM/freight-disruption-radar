"""W7 OD assignments/exposure; promotes W3 reference freight tables into Alembic."""
from alembic import op

revision = "202610200001"
down_revision = "202610150001"
branch_labels = None
depends_on = None

DDL = r"""
-- W7 reference SQL. Apply through Alembic after W6, not directly to shared DBs.
-- W3 freight definitions were reference-only; now included in the migration chain.
CREATE TABLE core.commodity_mappings (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source_release_id bigint NOT NULL REFERENCES meta.dataset_releases(id) ON DELETE RESTRICT,
    coding_scheme text NOT NULL,
    source_code text NOT NULL,
    commodity_id bigint NOT NULL REFERENCES core.commodities(id) ON DELETE RESTRICT,
    CONSTRAINT uq_commodity_mappings_release_scheme_code UNIQUE
        (source_release_id, coding_scheme, source_code),
    CONSTRAINT ck_commodity_mappings_text CHECK (
        coding_scheme ~ '[^[:space:]]' AND source_code ~ '[^[:space:]]')
);
CREATE INDEX ix_commodity_mappings_commodity ON core.commodity_mappings (commodity_id);

CREATE TABLE core.freight_flows (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source_release_id bigint NOT NULL REFERENCES meta.dataset_releases(id) ON DELETE RESTRICT,
    source_record_id text NOT NULL,
    origin_zone_id bigint NOT NULL REFERENCES core.freight_zones(id) ON DELETE RESTRICT,
    destination_zone_id bigint NOT NULL REFERENCES core.freight_zones(id) ON DELETE RESTRICT,
    commodity_id bigint NOT NULL REFERENCES core.commodities(id) ON DELETE RESTRICT,
    transport_mode_id bigint NOT NULL REFERENCES core.transport_modes(id) ON DELETE RESTRICT,
    period_start date NOT NULL,
    period_end date NOT NULL,
    tonnage numeric NOT NULL,
    monetary_value numeric,
    currency_code text,
    price_basis text,
    CONSTRAINT uq_freight_flows_release_record UNIQUE (source_release_id, source_record_id),
    CONSTRAINT ck_freight_flows_record CHECK (source_record_id ~ '[^[:space:]]'),
    CONSTRAINT ck_freight_flows_period CHECK (
        isfinite(period_start) AND isfinite(period_end) AND period_end > period_start),
    CONSTRAINT ck_freight_flows_tonnage CHECK (tonnage >= 0 AND tonnage < 'Infinity'::numeric),
    CONSTRAINT ck_freight_flows_value CHECK (
        monetary_value >= 0 AND monetary_value < 'Infinity'::numeric),
    CONSTRAINT ck_freight_flows_value_metadata CHECK (
        (monetary_value IS NULL AND currency_code IS NULL AND price_basis IS NULL)
        OR (monetary_value IS NOT NULL AND currency_code IS NOT NULL AND price_basis IS NOT NULL
            AND currency_code ~ '^[A-Z]{3}$' AND price_basis ~ '[^[:space:]]'))
);
CREATE INDEX ix_freight_flows_origin_destination ON core.freight_flows (origin_zone_id, destination_zone_id);
CREATE INDEX ix_freight_flows_destination ON core.freight_flows (destination_zone_id);
CREATE INDEX ix_freight_flows_commodity ON core.freight_flows (commodity_id);
CREATE INDEX ix_freight_flows_mode ON core.freight_flows (transport_mode_id);
CREATE INDEX ix_freight_flows_release_period ON core.freight_flows (source_release_id, period_start, period_end);

ALTER TABLE core.zone_connectors ADD CONSTRAINT uq_zone_connectors_assignment
    UNIQUE (id, zone_id, network_release_id, graph_version);

CREATE TABLE analytics.od_route_assignments (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    origin_zone_id bigint NOT NULL REFERENCES core.freight_zones(id),
    destination_zone_id bigint NOT NULL REFERENCES core.freight_zones(id),
    network_release_id bigint NOT NULL REFERENCES meta.dataset_releases(id),
    graph_version text NOT NULL CHECK (graph_version ~ '[^[:space:]]'),
    origin_connector_id bigint NOT NULL,
    destination_connector_id bigint NOT NULL,
    assignment_version text NOT NULL CHECK (assignment_version ~ '[^[:space:]]'),
    status text NOT NULL CHECK (status IN ('ok','unreachable','unresolved')),
    distance_m double precision,
    computed_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (origin_zone_id,destination_zone_id,network_release_id,graph_version,assignment_version),
    UNIQUE (id,network_release_id,graph_version),
    FOREIGN KEY (origin_connector_id,origin_zone_id,network_release_id,graph_version)
        REFERENCES core.zone_connectors(id,zone_id,network_release_id,graph_version),
    FOREIGN KEY (destination_connector_id,destination_zone_id,network_release_id,graph_version)
        REFERENCES core.zone_connectors(id,zone_id,network_release_id,graph_version),
    CHECK ((status='ok' AND distance_m IS NOT NULL AND distance_m>=0
            AND distance_m<'Infinity'::double precision)
        OR (status<>'ok' AND distance_m IS NULL))
);
CREATE TABLE analytics.od_route_edges (
    assignment_id bigint NOT NULL,
    sequence_no integer NOT NULL CHECK (sequence_no>=0),
    edge_id bigint NOT NULL,
    network_release_id bigint NOT NULL,
    graph_version text NOT NULL,
    PRIMARY KEY (assignment_id,sequence_no),
    FOREIGN KEY (assignment_id,network_release_id,graph_version)
        REFERENCES analytics.od_route_assignments(id,network_release_id,graph_version) ON DELETE CASCADE,
    FOREIGN KEY (edge_id,network_release_id,graph_version)
        REFERENCES core.road_edges(id,network_release_id,graph_version)
);
CREATE INDEX ix_od_route_edges_edge ON analytics.od_route_edges(edge_id,network_release_id,graph_version);

-- Validate after the whole route is written, including direct SQL writes.
CREATE FUNCTION analytics.validate_od_route(p_id bigint) RETURNS void LANGUAGE plpgsql AS $$
DECLARE a record; o record; d record; n integer; total double precision;
BEGIN
    SELECT * INTO a FROM analytics.od_route_assignments WHERE id=p_id FOR UPDATE;
    IF NOT FOUND THEN RETURN; END IF;
    SELECT * INTO STRICT o FROM core.zone_connectors WHERE id=a.origin_connector_id;
    SELECT * INTO STRICT d FROM core.zone_connectors WHERE id=a.destination_connector_id;
    SELECT count(*),coalesce(sum(e.length_m),0) INTO n,total
    FROM analytics.od_route_edges r JOIN core.road_edges e
      ON (e.id,e.network_release_id,e.graph_version)=(r.edge_id,r.network_release_id,r.graph_version)
    WHERE r.assignment_id=p_id;
    IF a.status<>'ok' THEN
        IF n<>0 THEN RAISE EXCEPTION 'Failed route must have no edges'; END IF;
        RETURN;
    END IF;
    IF o.status<>'resolved' OR d.status<>'resolved' OR NOT o.validated OR NOT d.validated THEN
        RAISE EXCEPTION 'Successful route requires validated resolved connectors';
    END IF;
    IF abs(a.distance_m-total)>greatest(0.001,total*1e-9) THEN
        RAISE EXCEPTION 'Route distance differs from sum of edge lengths';
    END IF;
    IF n=0 THEN
        IF o.road_node_id<>d.road_node_id THEN RAISE EXCEPTION 'Empty route has different endpoints'; END IF;
        RETURN;
    END IF;
    IF (SELECT min(sequence_no)<>0 OR max(sequence_no)<>n-1 FROM analytics.od_route_edges WHERE assignment_id=p_id) THEN
        RAISE EXCEPTION 'Route sequence must be contiguous from zero';
    END IF;
    IF EXISTS (
      SELECT 1 FROM (
        SELECT r.sequence_no,e.from_node_id,e.to_node_id,
          lag(e.to_node_id) OVER (ORDER BY r.sequence_no) AS previous_node
        FROM analytics.od_route_edges r JOIN core.road_edges e
          ON (e.id,e.network_release_id,e.graph_version)=(r.edge_id,r.network_release_id,r.graph_version)
        WHERE r.assignment_id=p_id
      ) path WHERE (sequence_no=0 AND from_node_id<>o.road_node_id)
        OR (sequence_no>0 AND from_node_id<>previous_node)
        OR (sequence_no=n-1 AND to_node_id<>d.road_node_id)
    ) THEN RAISE EXCEPTION 'Route edges do not form a directed path between connectors'; END IF;
END $$;
CREATE FUNCTION analytics.check_od_route() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF TG_TABLE_NAME='od_route_assignments' THEN
        PERFORM analytics.validate_od_route(NEW.id);
    ELSE
        IF TG_OP<>'INSERT' THEN PERFORM analytics.validate_od_route(OLD.assignment_id); END IF;
        IF TG_OP<>'DELETE' THEN PERFORM analytics.validate_od_route(NEW.assignment_id); END IF;
    END IF;
    RETURN NULL;
END $$;
CREATE CONSTRAINT TRIGGER od_assignment_valid AFTER INSERT OR UPDATE ON analytics.od_route_assignments
    DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION analytics.check_od_route();
CREATE CONSTRAINT TRIGGER od_edges_valid AFTER INSERT OR UPDATE OR DELETE ON analytics.od_route_edges
    DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION analytics.check_od_route();

-- Published graph snapshots/connectors used by assignments must remain immutable.
CREATE FUNCTION analytics.protect_route_inputs() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF TG_TABLE_NAME='zone_connectors' THEN
        IF EXISTS (SELECT 1 FROM analytics.od_route_assignments
            WHERE origin_connector_id=OLD.id OR destination_connector_id=OLD.id) THEN
            RAISE EXCEPTION 'Connector is used by a saved route; create a new graph version';
        END IF;
    ELSE
        IF EXISTS (SELECT 1 FROM analytics.od_route_edges WHERE
            (edge_id,network_release_id,graph_version)=(OLD.id,OLD.network_release_id,OLD.graph_version)) THEN
            RAISE EXCEPTION 'Edge is used by a saved route; create a new graph version';
        END IF;
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER od_connector_immutable BEFORE UPDATE ON core.zone_connectors
    FOR EACH ROW EXECUTE FUNCTION analytics.protect_route_inputs();
CREATE TRIGGER od_edge_immutable BEFORE UPDATE ON core.road_edges
    FOR EACH ROW EXECUTE FUNCTION analytics.protect_route_inputs();

-- Each flow contributes once per directed edge, even if a path repeats an edge.
-- Keep release, period, graph and assignment versions separate; never sum versions.
CREATE MATERIALIZED VIEW analytics.mv_edge_freight_load AS
SELECT r.edge_id,a.network_release_id,a.graph_version,a.assignment_version,
       f.source_release_id AS freight_release_id,f.period_start,f.period_end,f.commodity_id,
       count(*)::bigint AS flow_count,sum(f.tonnage) AS tonnage
FROM (SELECT DISTINCT assignment_id,edge_id FROM analytics.od_route_edges) r
JOIN analytics.od_route_assignments a ON a.id=r.assignment_id AND a.status='ok'
JOIN core.freight_flows f ON f.origin_zone_id=a.origin_zone_id AND f.destination_zone_id=a.destination_zone_id
JOIN core.transport_modes m ON m.id=f.transport_mode_id AND m.code='road'
GROUP BY r.edge_id,a.network_release_id,a.graph_version,a.assignment_version,
         f.source_release_id,f.period_start,f.period_end,f.commodity_id;
CREATE UNIQUE INDEX uq_edge_freight_load ON analytics.mv_edge_freight_load
    (edge_id,network_release_id,graph_version,assignment_version,freight_release_id,period_start,period_end,commodity_id);

-- Exact release and freight period selection. Annual exposure is not observed loss.
CREATE FUNCTION analytics.freight_exposure(
    p_run_id bigint,p_freight_release_id bigint,p_assignment_version text,
    p_period_start date,p_period_end date
) RETURNS TABLE (commodity_id bigint,commodity text,total_flows bigint,assigned_flows bigint,
    exposed_flows bigint,total_tonnage numeric,exposed_tonnage numeric)
LANGUAGE sql STABLE AS $$
WITH selected AS (
    SELECT f.*,a.id AS assignment_id,
      EXISTS (SELECT 1 FROM analytics.od_route_edges e
        JOIN analytics.hazard_road_impacts i
          ON (i.edge_id,i.network_release_id,i.graph_version)=(e.edge_id,e.network_release_id,e.graph_version)
        WHERE e.assignment_id=a.id AND i.run_id=p_run_id) AS exposed
    FROM core.freight_flows f
    JOIN core.transport_modes m ON m.id=f.transport_mode_id AND m.code='road'
    CROSS JOIN analytics.impact_runs run
    LEFT JOIN analytics.od_route_assignments a
      ON a.origin_zone_id=f.origin_zone_id AND a.destination_zone_id=f.destination_zone_id
      AND a.network_release_id=run.network_release_id AND a.graph_version=run.graph_version
      AND a.assignment_version=p_assignment_version AND a.status='ok'
    WHERE run.id=p_run_id AND f.source_release_id=p_freight_release_id
      AND f.period_start=p_period_start AND f.period_end=p_period_end
)
SELECT c.id,c.name,count(*),count(s.assignment_id),count(*) FILTER (WHERE s.exposed),
       sum(s.tonnage),coalesce(sum(s.tonnage) FILTER (WHERE s.exposed),0)
FROM selected s JOIN core.commodities c ON c.id=s.commodity_id
GROUP BY c.id,c.name ORDER BY c.name,c.id
$$;
"""

def upgrade():
    op.execute(DDL)

def downgrade():
    op.execute("""
    DROP FUNCTION analytics.freight_exposure(bigint,bigint,text,date,date);
    DROP MATERIALIZED VIEW analytics.mv_edge_freight_load;
    DROP TRIGGER od_connector_immutable ON core.zone_connectors;
    DROP TRIGGER od_edge_immutable ON core.road_edges;
    DROP FUNCTION analytics.protect_route_inputs();
    DROP TABLE analytics.od_route_edges;
    DROP TABLE analytics.od_route_assignments;
    DROP FUNCTION analytics.check_od_route();
    DROP FUNCTION analytics.validate_od_route(bigint);
    ALTER TABLE core.zone_connectors DROP CONSTRAINT uq_zone_connectors_assignment;
    DROP TABLE core.freight_flows;
    DROP TABLE core.commodity_mappings;
    """)

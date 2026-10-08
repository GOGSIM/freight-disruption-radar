-- W4 reference design. Apply to a disposable DB; production uses Alembic.
CREATE TABLE core.road_nodes (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    network_release_id bigint NOT NULL REFERENCES meta.dataset_releases(id),
    graph_version text NOT NULL CHECK (graph_version ~ '[^[:space:]]'),
    source_record_id text NOT NULL CHECK (source_record_id ~ '[^[:space:]]'),
    geom geometry(Point,4326) NOT NULL,
    CONSTRAINT uq_road_nodes_source UNIQUE (network_release_id,graph_version,source_record_id),
    CONSTRAINT uq_road_nodes_snapshot UNIQUE (id,network_release_id,graph_version),
    CONSTRAINT ck_road_nodes_geom CHECK (NOT ST_IsEmpty(geom) AND ST_IsValid(geom)
        AND ST_X(geom) BETWEEN -180 AND 180 AND ST_Y(geom) BETWEEN -90 AND 90)
);
CREATE INDEX ix_road_nodes_geom ON core.road_nodes USING gist(geom);

CREATE TABLE core.road_edges (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    network_release_id bigint NOT NULL REFERENCES meta.dataset_releases(id),
    graph_version text NOT NULL CHECK (graph_version ~ '[^[:space:]]'),
    source_record_id text NOT NULL CHECK (source_record_id ~ '[^[:space:]]'),
    from_node_id bigint NOT NULL,
    to_node_id bigint NOT NULL,
    road_class text NOT NULL CHECK (road_class ~ '[^[:space:]]'),
    length_m double precision NOT NULL,
    geom geometry(LineString,4326) NOT NULL,
    CONSTRAINT uq_road_edges_source UNIQUE (network_release_id,graph_version,source_record_id),
    CONSTRAINT uq_road_edges_snapshot UNIQUE (id,network_release_id,graph_version),
    CONSTRAINT fk_road_edges_from FOREIGN KEY (from_node_id,network_release_id,graph_version)
        REFERENCES core.road_nodes(id,network_release_id,graph_version),
    CONSTRAINT fk_road_edges_to FOREIGN KEY (to_node_id,network_release_id,graph_version)
        REFERENCES core.road_nodes(id,network_release_id,graph_version),
    CONSTRAINT ck_road_edges_length CHECK (length_m > 0 AND length_m < 'Infinity'::double precision),
    CONSTRAINT ck_road_edges_geom CHECK (NOT ST_IsEmpty(geom) AND ST_IsValid(geom)
        AND ST_XMin(Box3D(geom)) >= -180 AND ST_XMax(Box3D(geom)) <= 180
        AND ST_YMin(Box3D(geom)) >= -90 AND ST_YMax(Box3D(geom)) <= 90)
);
CREATE INDEX ix_road_edges_geom ON core.road_edges USING gist(geom);
CREATE INDEX ix_road_edges_from ON core.road_edges(from_node_id);
CREATE INDEX ix_road_edges_to ON core.road_edges(to_node_id);

ALTER TABLE core.freight_zones ADD CONSTRAINT uq_freight_zones_release UNIQUE(id,source_release_id);
CREATE TABLE core.zone_connectors (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    zone_id bigint NOT NULL,
    source_release_id bigint NOT NULL,
    network_release_id bigint NOT NULL REFERENCES meta.dataset_releases(id),
    graph_version text NOT NULL CHECK (graph_version ~ '[^[:space:]]'),
    road_node_id bigint,
    method text NOT NULL CHECK (method IN ('point_on_surface_nearest','manual')),
    connector_distance_m double precision,
    status text NOT NULL,
    validated boolean NOT NULL DEFAULT false,
    reason text,
    CONSTRAINT uq_zone_connectors_zone_graph UNIQUE(zone_id,network_release_id,graph_version),
    CONSTRAINT uq_zone_connectors_assignment UNIQUE(id,zone_id,network_release_id,graph_version),
    CONSTRAINT fk_zone_connectors_zone FOREIGN KEY(zone_id,source_release_id)
        REFERENCES core.freight_zones(id,source_release_id),
    CONSTRAINT fk_zone_connectors_node FOREIGN KEY(road_node_id,network_release_id,graph_version)
        REFERENCES core.road_nodes(id,network_release_id,graph_version),
    CONSTRAINT ck_zone_connectors_state CHECK (
        (status='resolved' AND road_node_id IS NOT NULL AND connector_distance_m IS NOT NULL
            AND connector_distance_m >= 0 AND connector_distance_m < 'Infinity'::double precision)
        OR (status='unresolved' AND road_node_id IS NULL AND connector_distance_m IS NULL
            AND NOT validated AND reason IS NOT NULL AND reason ~ '[^[:space:]]'))
);
CREATE INDEX ix_zone_connectors_node ON core.zone_connectors(road_node_id);
CREATE INDEX ix_zone_connectors_network ON core.zone_connectors(network_release_id,graph_version);

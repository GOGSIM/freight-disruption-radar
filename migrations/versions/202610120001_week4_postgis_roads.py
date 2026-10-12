"""Create PostGIS road graph tables for the Week 4 native routing slice.

Revision ID: 202610120001
Revises: 202609250001
Create Date: 2026-10-12 00:00:00
"""

from __future__ import annotations

from alembic import op

revision = "202610120001"
down_revision = "202609250001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("create extension if not exists postgis")
    op.execute(
        """
        create table core.freight_zones (
            id bigint generated always as identity primary key,
            source_release_id bigint not null
                references meta.dataset_releases(id) on delete restrict,
            source_record_id text not null,
            name text not null,
            geom geometry(MultiPolygon, 4326) not null,
            constraint uq_freight_zones_release_record unique (source_release_id, source_record_id),
            constraint ck_freight_zones_text check (
                source_record_id ~ '[^[:space:]]' and name ~ '[^[:space:]]'),
            constraint ck_freight_zones_geom check (not ST_IsEmpty(geom) and ST_IsValid(geom))
        );
        create index ix_freight_zones_geom on core.freight_zones using gist (geom);

        create table core.road_nodes (
            id bigint not null,
            network_release_id bigint not null
                references meta.dataset_releases(id) on delete restrict,
            graph_version text not null check (graph_version ~ '[^[:space:]]'),
            source_record_id text not null check (source_record_id ~ '[^[:space:]]'),
            geom geometry(Point, 4326) not null,
            constraint pk_road_nodes primary key (id, network_release_id, graph_version),
            constraint uq_road_nodes_source unique (
                network_release_id, graph_version, source_record_id),
            constraint ck_road_nodes_geom check (
                not ST_IsEmpty(geom) and ST_IsValid(geom)
                and ST_X(geom) between -180 and 180 and ST_Y(geom) between -90 and 90)
        );
        create index ix_road_nodes_geom on core.road_nodes using gist (geom);

        create table core.road_edges (
            id bigint not null,
            network_release_id bigint not null
                references meta.dataset_releases(id) on delete restrict,
            graph_version text not null check (graph_version ~ '[^[:space:]]'),
            source_record_id text not null check (source_record_id ~ '[^[:space:]]'),
            osm_way_id bigint,
            from_node_id bigint not null,
            to_node_id bigint not null,
            road_class text not null check (road_class ~ '[^[:space:]]'),
            length_m double precision not null,
            geom geometry(LineString, 4326) not null,
            constraint pk_road_edges primary key (id, network_release_id, graph_version),
            constraint uq_road_edges_source unique (
                network_release_id, graph_version, source_record_id),
            constraint fk_road_edges_from foreign key (
                from_node_id, network_release_id, graph_version)
                references core.road_nodes (id, network_release_id, graph_version),
            constraint fk_road_edges_to foreign key (
                to_node_id, network_release_id, graph_version)
                references core.road_nodes (id, network_release_id, graph_version),
            constraint ck_road_edges_length check (
                length_m > 0 and length_m < 'Infinity'::double precision),
            constraint ck_road_edges_geom check (
                not ST_IsEmpty(geom) and ST_IsValid(geom)
                and ST_XMin(Box3D(geom)) >= -180 and ST_XMax(Box3D(geom)) <= 180
                and ST_YMin(Box3D(geom)) >= -90 and ST_YMax(Box3D(geom)) <= 90)
        );
        create index ix_road_edges_geom on core.road_edges using gist (geom);
        create index ix_road_edges_from on core.road_edges (from_node_id);
        create index ix_road_edges_to on core.road_edges (to_node_id);

        create table core.zone_connectors (
            id bigint generated always as identity primary key,
            zone_id bigint not null references core.freight_zones(id) on delete cascade,
            network_release_id bigint not null
                references meta.dataset_releases(id) on delete restrict,
            graph_version text not null check (graph_version ~ '[^[:space:]]'),
            road_node_id bigint,
            method text not null check (method in ('point_on_surface_nearest', 'manual')),
            connector_distance_m double precision,
            status text not null check (status in ('resolved', 'unresolved')),
            validated boolean not null default false,
            reason text,
            constraint uq_zone_connectors_zone_graph unique (
                zone_id, network_release_id, graph_version),
            constraint fk_zone_connectors_node foreign key (
                road_node_id, network_release_id, graph_version)
                references core.road_nodes (id, network_release_id, graph_version),
            constraint ck_zone_connectors_state check (
                (status = 'resolved' and road_node_id is not null
                    and connector_distance_m is not null and connector_distance_m >= 0
                    and connector_distance_m < 'Infinity'::double precision)
                or (status = 'unresolved' and road_node_id is null
                    and connector_distance_m is null and not validated
                    and reason is not null and reason ~ '[^[:space:]]'))
        );
        create index ix_zone_connectors_node on core.zone_connectors (road_node_id);
        create index ix_zone_connectors_network on core.zone_connectors (
            network_release_id, graph_version);
        """
    )


def downgrade() -> None:
    op.execute("drop table if exists core.zone_connectors")
    op.execute("drop table if exists core.road_edges")
    op.execute("drop table if exists core.road_nodes")
    op.execute("drop table if exists core.freight_zones")

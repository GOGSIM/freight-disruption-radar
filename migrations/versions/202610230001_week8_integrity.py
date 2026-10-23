from alembic import op

revision = '202610230001'
down_revision = '202610220001'
branch_labels = None
depends_on = None


def upgrade():
    op.execute('''
        LOCK TABLE meta.dataset_releases, core.freight_zones IN SHARE ROW EXCLUSIVE MODE;
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM meta.dataset_releases WHERE provenance_kind='external'
                GROUP BY source_id,upstream_version,sha256 HAVING count(*)>1) THEN
                RAISE EXCEPTION 'Duplicate external release artifacts; resolve explicitly before W8 migration';
            END IF;
            IF EXISTS (SELECT 1 FROM meta.dataset_releases WHERE provenance_kind='synthetic'
                GROUP BY source_id,synthetic_key HAVING count(*)>1) THEN
                RAISE EXCEPTION 'Duplicate synthetic release keys; resolve explicitly before W8 migration';
            END IF;
            IF EXISTS (SELECT 1 FROM core.freight_zones WHERE NOT (
                ST_XMin(Box3D(geom)) >= -180 AND ST_XMax(Box3D(geom)) <= 180
                AND ST_YMin(Box3D(geom)) >= -90 AND ST_YMax(Box3D(geom)) <= 90)) THEN
                RAISE EXCEPTION 'Freight zones outside WGS84; correct source data before W8 migration';
            END IF;
        END $$;
        CREATE UNIQUE INDEX uq_dataset_releases_external_artifact
            ON meta.dataset_releases(source_id,upstream_version,sha256)
            WHERE provenance_kind='external';
        CREATE UNIQUE INDEX uq_dataset_releases_synthetic_key
            ON meta.dataset_releases(source_id,synthetic_key)
            WHERE provenance_kind='synthetic';
        ALTER TABLE core.freight_zones ADD CONSTRAINT ck_freight_zones_wgs84 CHECK (
            ST_XMin(Box3D(geom)) >= -180 AND ST_XMax(Box3D(geom)) <= 180
            AND ST_YMin(Box3D(geom)) >= -90 AND ST_YMax(Box3D(geom)) <= 90);
        CREATE INDEX ix_impact_runs_network ON analytics.impact_runs(network_release_id,graph_version);
        CREATE INDEX ix_od_assignments_destination ON analytics.od_route_assignments(destination_zone_id);
        CREATE INDEX ix_od_assignments_network ON analytics.od_route_assignments(network_release_id,graph_version,assignment_version);
        CREATE INDEX ix_od_assignments_origin_connector ON analytics.od_route_assignments(origin_connector_id,origin_zone_id,network_release_id,graph_version);
        CREATE INDEX ix_od_assignments_destination_connector ON analytics.od_route_assignments(destination_connector_id,destination_zone_id,network_release_id,graph_version);
    ''')


def downgrade():
    op.execute('''
        DROP INDEX analytics.ix_od_assignments_destination_connector;
        DROP INDEX analytics.ix_od_assignments_origin_connector;
        DROP INDEX analytics.ix_od_assignments_network;
        DROP INDEX analytics.ix_od_assignments_destination;
        DROP INDEX analytics.ix_impact_runs_network;
        ALTER TABLE core.freight_zones DROP CONSTRAINT ck_freight_zones_wgs84;
        DROP INDEX meta.uq_dataset_releases_synthetic_key;
        DROP INDEX meta.uq_dataset_releases_external_artifact;
    ''')

"""Create Week 5 hazard tables. Frozen SQL; independent of reference file edits."""
from alembic import op
revision = "202610140001"
down_revision = "202610120001"
branch_labels = None
depends_on = None

HAZARD_DDL = r"""
-- W5 design/reference SQL for review with #3. Production schema uses Alembic.
-- Requires W2 foundation and PostGIS. Do not apply directly to a shared database.
CREATE TABLE core.hazard_types (
    id bigint GENERATED ALWAYS AS IDENTITY CONSTRAINT pk_hazard_types PRIMARY KEY,
    code text NOT NULL,
    name text NOT NULL,
    CONSTRAINT uq_hazard_types_code UNIQUE (code),
    CONSTRAINT ck_hazard_types_code CHECK (code ~ '^[a-z][a-z0-9_]*$'),
    CONSTRAINT ck_hazard_types_name CHECK (name ~ '[^[:space:]]')
);

CREATE TABLE core.hazard_events (
    id bigint GENERATED ALWAYS AS IDENTITY CONSTRAINT pk_hazard_events PRIMARY KEY,
    source_release_id bigint NOT NULL,
    source_record_id text NOT NULL,
    hazard_type_id bigint NOT NULL,
    start_at timestamptz NOT NULL,
    end_at timestamptz,
    severity double precision,
    CONSTRAINT fk_hazard_events_release FOREIGN KEY (source_release_id)
        REFERENCES meta.dataset_releases(id) ON DELETE RESTRICT,
    CONSTRAINT fk_hazard_events_type FOREIGN KEY (hazard_type_id)
        REFERENCES core.hazard_types(id) ON DELETE RESTRICT,
    CONSTRAINT uq_hazard_events_source UNIQUE (source_release_id, source_record_id),
    CONSTRAINT ck_hazard_events_record CHECK (source_record_id ~ '[^[:space:]]'),
    CONSTRAINT ck_hazard_events_period CHECK (isfinite(start_at)
        AND (end_at IS NULL OR (isfinite(end_at) AND end_at >= start_at))),
    CONSTRAINT ck_hazard_events_severity CHECK (severity BETWEEN 0 AND 1)
);
CREATE INDEX ix_hazard_events_type_start ON core.hazard_events(hazard_type_id, start_at);
CREATE INDEX ix_hazard_events_start ON core.hazard_events(start_at);

CREATE TABLE core.hazard_geometries (
    id bigint GENERATED ALWAYS AS IDENTITY CONSTRAINT pk_hazard_geometries PRIMARY KEY,
    hazard_id bigint NOT NULL,
    geometry_key text NOT NULL,
    -- May refer to an administrative-boundary release different from the event release.
    source_release_id bigint NOT NULL,
    geom geometry(Geometry,4326) NOT NULL,
    geometry_method text NOT NULL,
    geometry_parameters jsonb NOT NULL DEFAULT '{}'::jsonb,
    confidence double precision NOT NULL,
    CONSTRAINT fk_hazard_geometries_event FOREIGN KEY (hazard_id)
        REFERENCES core.hazard_events(id) ON DELETE RESTRICT,
    CONSTRAINT fk_hazard_geometries_release FOREIGN KEY (source_release_id)
        REFERENCES meta.dataset_releases(id) ON DELETE RESTRICT,
    CONSTRAINT uq_hazard_geometries_key UNIQUE (hazard_id, geometry_key),
    CONSTRAINT ck_hazard_geometries_key CHECK (geometry_key ~ '[^[:space:]]'),
    CONSTRAINT ck_hazard_geometries_method CHECK (geometry_method IN ('source', 'fixture', 'buffer', 'bbox', 'source-geojson', 'designated-area-centroid', 'designated-area-centroids')),
    CONSTRAINT ck_hazard_geometries_parameters CHECK (jsonb_typeof(geometry_parameters) = 'object'),
    CONSTRAINT ck_hazard_geometries_buffer CHECK (geometry_method <> 'buffer' OR
        CASE WHEN jsonb_typeof(geometry_parameters->'radius_m') = 'number'
            THEN (geometry_parameters->>'radius_m')::numeric > 0
                AND GeometryType(geom) = 'MULTIPOLYGON'
            ELSE false END),
    CONSTRAINT ck_hazard_geometries_confidence CHECK (confidence BETWEEN 0 AND 1),
    CONSTRAINT ck_hazard_geometries_geom CHECK (
        GeometryType(geom) IN ('POINT', 'MULTIPOINT', 'LINESTRING', 'POLYGON', 'MULTIPOLYGON')
        AND ST_NDims(geom) = 2 AND NOT ST_IsEmpty(geom) AND ST_IsValid(geom)
        AND ST_XMin(Box3D(geom)) >= -180 AND ST_XMax(Box3D(geom)) <= 180
        AND ST_YMin(Box3D(geom)) >= -90 AND ST_YMax(Box3D(geom)) <= 90)
);
CREATE INDEX ix_hazard_geometries_geom ON core.hazard_geometries USING gist(geom);
-- uq_hazard_geometries_key already covers lookups by hazard_id.
CREATE INDEX ix_hazard_geometries_release ON core.hazard_geometries(source_release_id);
"""

def upgrade():
    op.execute(HAZARD_DDL)

def downgrade():
    op.execute("DROP TABLE core.hazard_geometries")
    op.execute("DROP TABLE core.hazard_events")
    op.execute("DROP TABLE core.hazard_types")

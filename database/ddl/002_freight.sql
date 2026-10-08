-- W3 reference design for review with participant #3, not an Alembic migration.
-- Requires W2 foundation and PostGIS, in an empty disposable database.
CREATE TABLE core.freight_zones (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source_release_id bigint NOT NULL REFERENCES meta.dataset_releases(id) ON DELETE RESTRICT,
    source_record_id text NOT NULL,
    name text NOT NULL,
    geom geometry(MultiPolygon,4326) NOT NULL,
    CONSTRAINT uq_freight_zones_release_record UNIQUE (source_release_id, source_record_id),
    CONSTRAINT ck_freight_zones_text CHECK (
        source_record_id ~ '[^[:space:]]' AND name ~ '[^[:space:]]'),
    CONSTRAINT ck_freight_zones_geom CHECK (NOT ST_IsEmpty(geom) AND ST_IsValid(geom))
);
CREATE INDEX ix_freight_zones_geom ON core.freight_zones USING gist (geom);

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

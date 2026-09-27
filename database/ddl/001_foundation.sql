-- Reference SQL generated from participant 3 revision 202609250001.
-- Alembic is the executable source of truth. Disposable database only.
create schema if not exists meta;

create schema if not exists core;

CREATE TABLE meta.data_sources (
    id BIGSERIAL NOT NULL,
    code TEXT NOT NULL,
    name TEXT NOT NULL,
    description TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_data_sources PRIMARY KEY (id),
    CONSTRAINT ck_data_sources_code_nonblank CHECK (btrim(code) <> ''),
    CONSTRAINT ck_data_sources_code_lower CHECK (code = lower(code)),
    CONSTRAINT ck_data_sources_name_nonblank CHECK (btrim(name) <> ''),
    CONSTRAINT uq_data_sources_code UNIQUE (code)
);

CREATE TABLE core.countries (
    id BIGSERIAL NOT NULL,
    code TEXT NOT NULL,
    name TEXT NOT NULL,
    CONSTRAINT pk_countries PRIMARY KEY (id),
    CONSTRAINT ck_countries_code_iso2 CHECK (code ~ '^[A-Z]{2}$'),
    CONSTRAINT ck_countries_name_nonblank CHECK (btrim(name) <> ''),
    CONSTRAINT uq_countries_code UNIQUE (code)
);

CREATE TABLE core.commodities (
    id BIGSERIAL NOT NULL,
    code TEXT NOT NULL,
    name TEXT NOT NULL,
    description TEXT,
    CONSTRAINT pk_commodities PRIMARY KEY (id),
    CONSTRAINT ck_commodities_code_nonblank CHECK (btrim(code) <> ''),
    CONSTRAINT ck_commodities_code_lower CHECK (code = lower(code)),
    CONSTRAINT ck_commodities_name_nonblank CHECK (btrim(name) <> ''),
    CONSTRAINT uq_commodities_code UNIQUE (code)
);

CREATE TABLE core.transport_modes (
    id BIGSERIAL NOT NULL,
    code TEXT NOT NULL,
    name TEXT NOT NULL,
    CONSTRAINT pk_transport_modes PRIMARY KEY (id),
    CONSTRAINT ck_transport_modes_code_nonblank CHECK (btrim(code) <> ''),
    CONSTRAINT ck_transport_modes_name_nonblank CHECK (btrim(name) <> ''),
    CONSTRAINT uq_transport_modes_code UNIQUE (code)
);

CREATE TABLE meta.dataset_releases (
    id BIGSERIAL NOT NULL,
    source_id BIGINT NOT NULL,
    provenance_kind TEXT NOT NULL,
    upstream_version TEXT NOT NULL,
    synthetic_key TEXT,
    retrieved_at TIMESTAMP WITH TIME ZONE,
    source_url TEXT,
    sha256 TEXT,
    file_size BIGINT,
    spatial_scope TEXT NOT NULL,
    temporal_scope TEXT NOT NULL,
    schema_version TEXT NOT NULL,
    CONSTRAINT pk_dataset_releases PRIMARY KEY (id),
    CONSTRAINT ck_dataset_releases_kind CHECK (provenance_kind in ('external', 'synthetic')),
    CONSTRAINT ck_dataset_releases_upstream_nonblank CHECK (btrim(upstream_version) <> ''),
    CONSTRAINT ck_dataset_releases_spatial_nonblank CHECK (btrim(spatial_scope) <> ''),
    CONSTRAINT ck_dataset_releases_temporal_nonblank CHECK (btrim(temporal_scope) <> ''),
    CONSTRAINT ck_dataset_releases_schema_nonblank CHECK (btrim(schema_version) <> ''),
    CONSTRAINT ck_dataset_releases_synthetic_key CHECK (provenance_kind <> 'synthetic' or (synthetic_key is not null and btrim(synthetic_key) <> '')),
    CONSTRAINT ck_dataset_releases_external_provenance CHECK (provenance_kind <> 'external' or (synthetic_key is null and retrieved_at is not null and source_url is not null and btrim(source_url) <> '' and sha256 is not null and file_size is not null)),
    CONSTRAINT ck_dataset_releases_artifact_pair CHECK ((sha256 is null and file_size is null) or (sha256 is not null and file_size is not null)),
    CONSTRAINT ck_dataset_releases_sha256 CHECK (sha256 is null or sha256 ~ '^[0-9a-f]{64}$'),
    CONSTRAINT ck_dataset_releases_file_size CHECK (file_size is null or file_size >= 0),
    CONSTRAINT fk_dataset_releases_source_id_data_sources FOREIGN KEY(source_id) REFERENCES meta.data_sources (id) ON DELETE RESTRICT,
    CONSTRAINT uq_dataset_releases_identity UNIQUE (source_id, provenance_kind, upstream_version, synthetic_key)
);

CREATE TABLE core.regions (
    id BIGSERIAL NOT NULL,
    country_id BIGINT NOT NULL,
    coding_scheme TEXT NOT NULL,
    code TEXT NOT NULL,
    name TEXT NOT NULL,
    CONSTRAINT pk_regions PRIMARY KEY (id),
    CONSTRAINT ck_regions_coding_scheme_nonblank CHECK (btrim(coding_scheme) <> ''),
    CONSTRAINT ck_regions_code_nonblank CHECK (btrim(code) <> ''),
    CONSTRAINT ck_regions_name_nonblank CHECK (btrim(name) <> ''),
    CONSTRAINT fk_regions_country_id_countries FOREIGN KEY(country_id) REFERENCES core.countries (id) ON DELETE RESTRICT,
    CONSTRAINT uq_regions_country_scheme_code UNIQUE (country_id, coding_scheme, code)
);

insert into core.transport_modes (id, code, name)
            values (1, 'road', 'Road freight')
            on conflict (code) do nothing;

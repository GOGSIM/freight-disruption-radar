"""SQLAlchemy metadata for the Week 2 database foundation."""

from __future__ import annotations

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    MetaData,
    Table,
    Text,
    UniqueConstraint,
    func,
)


naming_convention = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}

metadata = MetaData(naming_convention=naming_convention)


data_sources = Table(
    "data_sources",
    metadata,
    Column("id", BigInteger, primary_key=True),
    Column("code", Text, nullable=False),
    Column("name", Text, nullable=False),
    Column("description", Text),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
    UniqueConstraint("code", name="uq_data_sources_code"),
    CheckConstraint("btrim(code) <> ''", name="code_nonblank"),
    CheckConstraint("code = lower(code)", name="code_lower"),
    CheckConstraint("btrim(name) <> ''", name="name_nonblank"),
    schema="meta",
)

dataset_releases = Table(
    "dataset_releases",
    metadata,
    Column("id", BigInteger, primary_key=True),
    Column(
        "source_id",
        BigInteger,
        ForeignKey("meta.data_sources.id", name="fk_dataset_releases_source_id_data_sources"),
        nullable=False,
    ),
    Column("provenance_kind", Text, nullable=False),
    Column("upstream_version", Text, nullable=False),
    Column("synthetic_key", Text),
    Column("retrieved_at", DateTime(timezone=True)),
    Column("source_url", Text),
    Column("sha256", Text),
    Column("file_size", BigInteger),
    Column("spatial_scope", Text, nullable=False),
    Column("temporal_scope", Text, nullable=False),
    Column("schema_version", Text, nullable=False),
    CheckConstraint("provenance_kind in ('external', 'synthetic')", name="kind"),
    CheckConstraint("btrim(upstream_version) <> ''", name="upstream_nonblank"),
    CheckConstraint("btrim(spatial_scope) <> ''", name="spatial_nonblank"),
    CheckConstraint("btrim(temporal_scope) <> ''", name="temporal_nonblank"),
    CheckConstraint("btrim(schema_version) <> ''", name="schema_nonblank"),
    CheckConstraint(
        "provenance_kind <> 'synthetic' or "
        "(synthetic_key is not null and btrim(synthetic_key) <> '')",
        name="synthetic_key",
    ),
    CheckConstraint(
        "provenance_kind <> 'external' or "
        "(synthetic_key is null and retrieved_at is not null and "
        "source_url is not null and btrim(source_url) <> '' and "
        "sha256 is not null and file_size is not null)",
        name="external_provenance",
    ),
    CheckConstraint(
        "(sha256 is null and file_size is null) or (sha256 is not null and file_size is not null)",
        name="artifact_pair",
    ),
    CheckConstraint("sha256 is null or sha256 ~ '^[0-9a-f]{64}$'", name="sha256"),
    CheckConstraint("file_size is null or file_size >= 0", name="file_size"),
    UniqueConstraint("source_id", "provenance_kind", "upstream_version", "synthetic_key", name="uq_dataset_releases_identity"),
    schema="meta",
)

countries = Table(
    "countries",
    metadata,
    Column("id", BigInteger, primary_key=True),
    Column("code", Text, nullable=False),
    Column("name", Text, nullable=False),
    UniqueConstraint("code", name="uq_countries_code"),
    CheckConstraint("code ~ '^[A-Z]{2}$'", name="code_iso2"),
    CheckConstraint("btrim(name) <> ''", name="name_nonblank"),
    schema="core",
)

regions = Table(
    "regions",
    metadata,
    Column("id", BigInteger, primary_key=True),
    Column(
        "country_id",
        BigInteger,
        ForeignKey("core.countries.id", name="fk_regions_country_id_countries"),
        nullable=False,
    ),
    Column("coding_scheme", Text, nullable=False),
    Column("code", Text, nullable=False),
    Column("name", Text, nullable=False),
    UniqueConstraint("country_id", "coding_scheme", "code", name="uq_regions_country_scheme_code"),
    CheckConstraint("btrim(coding_scheme) <> ''", name="coding_scheme_nonblank"),
    CheckConstraint("btrim(code) <> ''", name="code_nonblank"),
    CheckConstraint("btrim(name) <> ''", name="name_nonblank"),
    schema="core",
)

commodities = Table(
    "commodities",
    metadata,
    Column("id", BigInteger, primary_key=True),
    Column("code", Text, nullable=False),
    Column("name", Text, nullable=False),
    Column("description", Text),
    UniqueConstraint("code", name="uq_commodities_code"),
    CheckConstraint("btrim(code) <> ''", name="code_nonblank"),
    CheckConstraint("code = lower(code)", name="code_lower"),
    CheckConstraint("btrim(name) <> ''", name="name_nonblank"),
    schema="core",
)

transport_modes = Table(
    "transport_modes",
    metadata,
    Column("id", BigInteger, primary_key=True),
    Column("code", Text, nullable=False),
    Column("name", Text, nullable=False),
    UniqueConstraint("code", name="uq_transport_modes_code"),
    CheckConstraint("btrim(code) <> ''", name="code_nonblank"),
    CheckConstraint("btrim(name) <> ''", name="name_nonblank"),
    schema="core",
)

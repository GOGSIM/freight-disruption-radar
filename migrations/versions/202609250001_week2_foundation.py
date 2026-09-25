"""Create Week 2 foundation schemas and seed road mode.

Revision ID: 202609250001
Revises:
Create Date: 2026-09-25 00:00:00
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "202609250001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(sa.text("create schema if not exists meta"))
    op.execute(sa.text("create schema if not exists core"))

    op.create_table(
        "data_sources",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("code", sa.Text(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("btrim(code) <> ''", name="code_nonblank"),
        sa.CheckConstraint("code = lower(code)", name="code_lower"),
        sa.CheckConstraint("btrim(name) <> ''", name="name_nonblank"),
        sa.PrimaryKeyConstraint("id", name="pk_data_sources"),
        sa.UniqueConstraint("code", name="uq_data_sources_code"),
        schema="meta",
    )
    op.create_table(
        "countries",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("code", sa.Text(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.CheckConstraint("code ~ '^[A-Z]{2}$'", name="code_iso2"),
        sa.CheckConstraint("btrim(name) <> ''", name="name_nonblank"),
        sa.PrimaryKeyConstraint("id", name="pk_countries"),
        sa.UniqueConstraint("code", name="uq_countries_code"),
        schema="core",
    )
    op.create_table(
        "commodities",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("code", sa.Text(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.CheckConstraint("btrim(code) <> ''", name="code_nonblank"),
        sa.CheckConstraint("code = lower(code)", name="code_lower"),
        sa.CheckConstraint("btrim(name) <> ''", name="name_nonblank"),
        sa.PrimaryKeyConstraint("id", name="pk_commodities"),
        sa.UniqueConstraint("code", name="uq_commodities_code"),
        schema="core",
    )
    op.create_table(
        "transport_modes",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("code", sa.Text(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.CheckConstraint("btrim(code) <> ''", name="code_nonblank"),
        sa.CheckConstraint("btrim(name) <> ''", name="name_nonblank"),
        sa.PrimaryKeyConstraint("id", name="pk_transport_modes"),
        sa.UniqueConstraint("code", name="uq_transport_modes_code"),
        schema="core",
    )
    op.create_table(
        "dataset_releases",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("source_id", sa.BigInteger(), nullable=False),
        sa.Column("provenance_kind", sa.Text(), nullable=False),
        sa.Column("upstream_version", sa.Text(), nullable=False),
        sa.Column("synthetic_key", sa.Text(), nullable=True),
        sa.Column("retrieved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("source_url", sa.Text(), nullable=True),
        sa.Column("sha256", sa.Text(), nullable=True),
        sa.Column("file_size", sa.BigInteger(), nullable=True),
        sa.Column("spatial_scope", sa.Text(), nullable=False),
        sa.Column("temporal_scope", sa.Text(), nullable=False),
        sa.Column("schema_version", sa.Text(), nullable=False),
        sa.CheckConstraint("provenance_kind in ('external', 'synthetic')", name="kind"),
        sa.CheckConstraint("btrim(upstream_version) <> ''", name="upstream_nonblank"),
        sa.CheckConstraint("btrim(spatial_scope) <> ''", name="spatial_nonblank"),
        sa.CheckConstraint("btrim(temporal_scope) <> ''", name="temporal_nonblank"),
        sa.CheckConstraint("btrim(schema_version) <> ''", name="schema_nonblank"),
        sa.CheckConstraint(
            "provenance_kind <> 'synthetic' or "
            "(synthetic_key is not null and btrim(synthetic_key) <> '')",
            name="synthetic_key",
        ),
        sa.CheckConstraint(
            "provenance_kind <> 'external' or "
            "(synthetic_key is null and retrieved_at is not null and "
            "source_url is not null and btrim(source_url) <> '' and "
            "sha256 is not null and file_size is not null)",
            name="external_provenance",
        ),
        sa.CheckConstraint(
            "(sha256 is null and file_size is null) or "
            "(sha256 is not null and file_size is not null)",
            name="artifact_pair",
        ),
        sa.CheckConstraint("sha256 is null or sha256 ~ '^[0-9a-f]{64}$'", name="sha256"),
        sa.CheckConstraint("file_size is null or file_size >= 0", name="file_size"),
        sa.ForeignKeyConstraint(
            ["source_id"],
            ["meta.data_sources.id"],
            name="fk_dataset_releases_source_id_data_sources",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_dataset_releases"),
        sa.UniqueConstraint(
            "source_id",
            "provenance_kind",
            "upstream_version",
            "synthetic_key",
            name="uq_dataset_releases_identity",
        ),
        schema="meta",
    )
    op.create_table(
        "regions",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("country_id", sa.BigInteger(), nullable=False),
        sa.Column("coding_scheme", sa.Text(), nullable=False),
        sa.Column("code", sa.Text(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.CheckConstraint("btrim(coding_scheme) <> ''", name="coding_scheme_nonblank"),
        sa.CheckConstraint("btrim(code) <> ''", name="code_nonblank"),
        sa.CheckConstraint("btrim(name) <> ''", name="name_nonblank"),
        sa.ForeignKeyConstraint(
            ["country_id"],
            ["core.countries.id"],
            name="fk_regions_country_id_countries",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_regions"),
        sa.UniqueConstraint("country_id", "coding_scheme", "code", name="uq_regions_country_scheme_code"),
        schema="core",
    )

    op.execute(
        sa.text(
            """
            insert into core.transport_modes (id, code, name)
            values (1, 'road', 'Road freight')
            on conflict (code) do nothing
            """
        )
    )


def downgrade() -> None:
    op.drop_table("regions", schema="core")
    op.drop_table("dataset_releases", schema="meta")
    op.drop_table("transport_modes", schema="core")
    op.drop_table("commodities", schema="core")
    op.drop_table("countries", schema="core")
    op.drop_table("data_sources", schema="meta")
    op.execute(sa.text("drop schema if exists core"))
    op.execute(sa.text("drop schema if exists meta"))

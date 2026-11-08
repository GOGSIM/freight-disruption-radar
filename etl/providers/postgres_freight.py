"""Release-scoped PostgreSQL sink for real Eurostat freight observations."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from decimal import Decimal

from etl.manifest import DataPackManifest
from etl.providers.base import LoadResult
from etl.providers.freight import FreightFlow, IngestionRun

NST_CANONICAL = {
    "GT01": (
        "agriculture",
        "Products of agriculture, hunting, and forestry; fish and other fishing products",
    ),
    "GT04": ("food", "Food products, beverages and tobacco"),
}


class MissingFreightMapping(ValueError):
    """A source zone or commodity has no mapping in the selected release."""


class PostgresFreightStore:
    def __init__(
        self, database_url: str, manifest: DataPackManifest, zone_release_id: int | None = None
    ) -> None:
        if manifest.type != "real" or len(manifest.sources) != 1:
            raise ValueError("PostgreSQL Eurostat loading requires one real pinned source")
        self.database_url = database_url.replace("postgresql+psycopg://", "postgresql://", 1)
        self.manifest = manifest
        self.zone_release_id = zone_release_id
        self.release_id: int | None = None

    @contextmanager
    def _connect(self) -> Iterator[object]:
        import psycopg

        with psycopg.connect(self.database_url) as connection:
            yield connection

    def prepare_release(self) -> int:
        """Create provenance and reviewed NST mappings before #1 seeds release-scoped zones."""
        with self._connect() as connection:
            release_id = self._release(connection)
            self._commodity_mappings(connection, release_id)
        self.release_id = release_id
        return release_id

    def _release(self, connection: object) -> int:
        source = self.manifest.sources[0]
        source_row = connection.execute(
            "INSERT INTO meta.data_sources(code,name) VALUES ('eurostat','Eurostat') "
            "ON CONFLICT(code) DO UPDATE SET name=EXCLUDED.name RETURNING id"
        ).fetchone()
        source_id = source_row[0]
        existing = connection.execute(
            "SELECT id,sha256,file_size,source_url FROM meta.dataset_releases "
            "WHERE source_id=%s AND provenance_kind='external' AND upstream_version=%s "
            "FOR UPDATE",
            (source_id, source.upstream_version),
        ).fetchone()
        if existing is not None:
            if existing[1:] != (source.sha256, source.file_size, source.url):
                raise ValueError(
                    "Eurostat release identity already belongs to different input bytes"
                )
            return existing[0]
        return connection.execute(
            "INSERT INTO meta.dataset_releases"
            "(source_id,provenance_kind,upstream_version,retrieved_at,source_url,sha256,"
            "file_size,spatial_scope,temporal_scope,schema_version) "
            "VALUES (%s,'external',%s,%s,%s,%s,%s,%s,%s,'freight-flow-v1') RETURNING id",
            (
                source_id,
                source.upstream_version,
                source.retrieved_at,
                source.url,
                source.sha256,
                source.file_size,
                self.manifest.spatial_scope,
                self.manifest.temporal_scope,
            ),
        ).fetchone()[0]

    @staticmethod
    def _commodity_mappings(connection: object, release_id: int) -> None:
        for source_code, (canonical, name) in NST_CANONICAL.items():
            connection.execute(
                "INSERT INTO core.commodities(code,name) VALUES (%s,%s) "
                "ON CONFLICT(code) DO NOTHING",
                (canonical, name),
            )
            commodity_id = connection.execute(
                "SELECT id FROM core.commodities WHERE code=%s", (canonical,)
            ).fetchone()[0]
            connection.execute(
                "INSERT INTO core.commodity_mappings"
                "(source_release_id,coding_scheme,source_code,commodity_id) "
                "VALUES (%s,'NST2007',%s,%s) "
                "ON CONFLICT(source_release_id,coding_scheme,source_code) DO NOTHING",
                (release_id, source_code, commodity_id),
            )
            row = connection.execute(
                "SELECT commodity_id FROM core.commodity_mappings "
                "WHERE source_release_id=%s AND coding_scheme='NST2007' AND source_code=%s",
                (release_id, source_code),
            ).fetchone()
            if row[0] != commodity_id:
                raise ValueError(f"Existing NST mapping conflicts for {source_code}")

    def load_freight_flows(
        self, records: list[FreightFlow], ingestion_run: IngestionRun
    ) -> LoadResult:
        if not records:
            raise ValueError("Real Eurostat extract contains no accepted observations")
        if self.zone_release_id is None or self.zone_release_id <= 0:
            raise MissingFreightMapping(
                "A reviewed --zone-release-id is required for database load"
            )
        inserted = skipped = 0
        with self._connect() as connection:
            release_id = self._release(connection)
            self._commodity_mappings(connection, release_id)
            connection.execute(
                "INSERT INTO core.transport_modes(code,name) VALUES ('road','Road') "
                "ON CONFLICT(code) DO NOTHING"
            )
            mode = connection.execute(
                "SELECT id FROM core.transport_modes WHERE code='road'"
            ).fetchone()[0]
            for record in records:
                if record.release_key != ingestion_run.release_key:
                    raise ValueError("Freight record belongs to another release")
                if (
                    record.data_pack != self.manifest.name
                    or record.manifest_version != self.manifest.version
                    or record.source_id != self.manifest.sources[0].id
                    or record.commodity_coding_scheme != "NST2007"
                    or record.zone_coding_scheme != "Eurostat-C_LOAD/C_UNLOAD"
                ):
                    raise ValueError("Freight record identity does not match its Eurostat manifest")
                if record.monetary_value is not None:
                    raise ValueError("Eurostat tonnage has no monetary observation")
                zones = connection.execute(
                    "SELECT source_record_id,id FROM core.freight_zones "
                    "WHERE source_release_id=%s AND source_record_id IN (%s,%s)",
                    (self.zone_release_id, record.origin_zone_code, record.destination_zone_code),
                ).fetchall()
                zone_ids = dict(zones)
                if (
                    record.origin_zone_code not in zone_ids
                    or record.destination_zone_code not in zone_ids
                ):
                    raise MissingFreightMapping(
                        f"Zone release {self.zone_release_id} lacks {record.origin_zone_code}/"
                        f"{record.destination_zone_code}"
                    )
                mapping = connection.execute(
                    "SELECT commodity_id FROM core.commodity_mappings "
                    "WHERE source_release_id=%s AND coding_scheme=%s AND source_code=%s",
                    (release_id, record.commodity_coding_scheme, record.commodity_code),
                ).fetchone()
                if mapping is None:
                    raise MissingFreightMapping(f"No NST mapping for {record.commodity_code}")
                existing = connection.execute(
                    "SELECT origin_zone_id,destination_zone_id,commodity_id,transport_mode_id,"
                    "period_start,period_end,tonnage,monetary_value FROM core.freight_flows "
                    "WHERE source_release_id=%s AND source_record_id=%s FOR UPDATE",
                    (release_id, record.source_record_id),
                ).fetchone()
                tonnage = Decimal(str(record.tonnage))
                expected = (
                    zone_ids[record.origin_zone_code],
                    zone_ids[record.destination_zone_code],
                    mapping[0],
                    mode,
                    record.period_start,
                    record.period_end,
                    tonnage,
                    None,
                )
                if existing is not None:
                    if tuple(existing) != expected:
                        raise ValueError(
                            "Existing freight row differs; create a new source release"
                        )
                    skipped += 1
                    continue
                connection.execute(
                    "INSERT INTO core.freight_flows"
                    "(source_release_id,source_record_id,origin_zone_id,destination_zone_id,"
                    "commodity_id,transport_mode_id,period_start,period_end,"
                    "tonnage,monetary_value) "
                    "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,NULL)",
                    (release_id, record.source_record_id, *expected[:7]),
                )
                inserted += 1
        self.release_id = release_id
        return LoadResult(inserted_count=inserted, skipped_count=skipped)

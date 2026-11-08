"""Atomic, release-scoped GDACS event and centroid persistence."""

from __future__ import annotations

import json

from etl.manifest import DataPackManifest
from etl.providers.base import LoadResult
from etl.providers.hazards import NormalizedHazardRecord


class PostgresGdacsStore:
    def __init__(self, database_url: str) -> None:
        self.database_url = database_url.replace("postgresql+psycopg://", "postgresql://", 1)
        self.release_id: int | None = None

    def load_hazards(
        self, records: list[NormalizedHazardRecord], manifest: DataPackManifest
    ) -> LoadResult:
        import psycopg

        if manifest.type != "real" or len(manifest.sources) != 1:
            raise ValueError("GDACS database load requires one real pinned source")
        source = manifest.sources[0]
        inserted = skipped = 0
        with psycopg.connect(self.database_url) as connection:
            source_id = connection.execute(
                "INSERT INTO meta.data_sources(code,name) VALUES ('gdacs','GDACS') "
                "ON CONFLICT(code) DO UPDATE SET name=EXCLUDED.name RETURNING id"
            ).fetchone()[0]
            release = connection.execute(
                "SELECT id,sha256,file_size,source_url FROM meta.dataset_releases "
                "WHERE source_id=%s AND provenance_kind='external' "
                "AND upstream_version=%s FOR UPDATE",
                (source_id, source.upstream_version),
            ).fetchone()
            if release is not None:
                if release[1:] != (source.sha256, source.file_size, source.url):
                    raise ValueError("GDACS release identity already belongs to different bytes")
                release_id = release[0]
            else:
                release_id = connection.execute(
                    "INSERT INTO meta.dataset_releases"
                    "(source_id,provenance_kind,upstream_version,retrieved_at,source_url,sha256,"
                    "file_size,spatial_scope,temporal_scope,schema_version) "
                    "VALUES (%s,'external',%s,%s,%s,%s,%s,%s,%s,'gdacs-geojson-v1') RETURNING id",
                    (
                        source_id,
                        source.upstream_version,
                        source.retrieved_at,
                        source.url,
                        source.sha256,
                        source.file_size,
                        manifest.spatial_scope,
                        manifest.temporal_scope,
                    ),
                ).fetchone()[0]
            for record in records:
                if not record.id.startswith(f"{manifest.name}:gdacs:") or record.source != "gdacs":
                    raise ValueError("GDACS record identity does not match its manifest")
                connection.execute(
                    "INSERT INTO core.hazard_types(code,name) VALUES (%s,%s) "
                    "ON CONFLICT(code) DO NOTHING",
                    (record.type, record.type),
                )
                type_id = connection.execute(
                    "SELECT id FROM core.hazard_types WHERE code=%s", (record.type,)
                ).fetchone()[0]
                existing = connection.execute(
                    "SELECT h.id,h.hazard_type_id,h.start_at,h.end_at,h.severity,"
                    "ST_Equals(g.geom,ST_SetSRID(ST_GeomFromGeoJSON(%s),4326)),"
                    "g.confidence,g.geometry_method "
                    "FROM core.hazard_events h JOIN core.hazard_geometries g "
                    "ON g.hazard_id=h.id AND g.geometry_key='centroid' "
                    "WHERE h.source_release_id=%s AND h.source_record_id=%s FOR UPDATE OF h",
                    (json.dumps(record.geometry), release_id, record.source_event_id),
                ).fetchone()
                if existing is not None:
                    if (
                        existing[1:5] != (type_id, record.start_at, record.end_at, record.severity)
                        or not existing[5]
                    ):
                        raise ValueError(
                            f"GDACS event changed within release: {record.source_event_id}"
                        )
                    if existing[6:] != (record.confidence, record.geometry_method):
                        raise ValueError(
                            f"GDACS geometry changed within release: {record.source_event_id}"
                        )
                    skipped += 1
                    continue
                event_id = connection.execute(
                    "INSERT INTO core.hazard_events"
                    "(source_release_id,source_record_id,hazard_type_id,start_at,end_at,severity) "
                    "VALUES (%s,%s,%s,%s,%s,%s) RETURNING id",
                    (
                        release_id,
                        record.source_event_id,
                        type_id,
                        record.start_at,
                        record.end_at,
                        record.severity,
                    ),
                ).fetchone()[0]
                connection.execute(
                    "INSERT INTO core.hazard_geometries"
                    "(hazard_id,geometry_key,source_release_id,geom,geometry_method,"
                    "geometry_parameters,confidence) "
                    "VALUES (%s,'centroid',%s,ST_SetSRID(ST_GeomFromGeoJSON(%s),4326),"
                    "'source-geojson','{}'::jsonb,%s)",
                    (event_id, release_id, json.dumps(record.geometry), record.confidence),
                )
                inserted += 1
        self.release_id = release_id
        return LoadResult(inserted_count=inserted, skipped_count=skipped)

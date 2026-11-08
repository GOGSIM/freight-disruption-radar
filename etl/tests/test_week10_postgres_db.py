"""Transactional Week 10 sink check on a migrated disposable PostgreSQL database."""

from __future__ import annotations

import os
from contextlib import contextmanager
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import pytest

from etl.manifest import load_manifest
from etl.providers.freight import FreightFlow, IngestionRun
from etl.providers.hazards import NormalizedHazardRecord
from etl.providers.postgres_freight import MissingFreightMapping, PostgresFreightStore
from etl.providers.postgres_gdacs import PostgresGdacsStore

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "data" / "packs" / "eu-nl-de-be-2024" / "manifest.yaml"


@pytest.mark.skipif(
    not os.getenv("DATABASE_URL"), reason="Requires migrated disposable DATABASE_URL"
)
def test_release_scoped_freight_load_repeat_and_atomic_failure() -> None:
    import psycopg

    manifest = load_manifest(MANIFEST).model_copy(deep=True)
    manifest.sources[0].upstream_version += "-test-" + uuid4().hex
    store = PostgresFreightStore(os.environ["DATABASE_URL"], manifest)
    with psycopg.connect(store.database_url) as connection:
        connection.execute("SELECT 1")  # begin outer transaction for final rollback

        @contextmanager
        def shared_connection():
            with connection.transaction():
                yield connection

        store._connect = shared_connection  # isolate all store calls in this test transaction
        try:
            release_id = store.prepare_release()
            zone_source_id = connection.execute(
                "INSERT INTO meta.data_sources(code,name) "
                "VALUES (%s,'Test zone polygons') RETURNING id",
                ("w10-zone-" + uuid4().hex,),
            ).fetchone()[0]
            zone_release_id = connection.execute(
                "INSERT INTO meta.dataset_releases"
                "(source_id,provenance_kind,upstream_version,synthetic_key,"
                "spatial_scope,temporal_scope,schema_version) "
                "VALUES (%s,'synthetic','test-v1',%s,'test NL/DE','test','zone-test-v1') "
                "RETURNING id",
                (zone_source_id, "w10-zone-" + uuid4().hex),
            ).fetchone()[0]
            store.zone_release_id = zone_release_id
            for code, wkt in (
                ("NL", "POLYGON((4 51,5 51,5 52,4 52,4 51))"),
                ("DE", "POLYGON((6 50,7 50,7 51,6 51,6 50))"),
            ):
                connection.execute(
                    "INSERT INTO core.freight_zones"
                    "(source_release_id,source_record_id,name,geom) "
                    "VALUES (%s,%s,%s,ST_Multi(ST_GeomFromText(%s,4326)))",
                    (zone_release_id, code, code, wkt),
                )
            run = IngestionRun(
                "test-run",
                "eurostat",
                manifest.name,
                manifest.version,
                "test-release",
                manifest.sources[0].sha256,
                1,
                1,
                "loaded",
            )
            flow = FreightFlow(
                data_pack=manifest.name,
                manifest_version=manifest.version,
                source_id=manifest.sources[0].id,
                release_key=run.release_key,
                source_record_id="GT01-test",
                origin_zone_code="NL",
                destination_zone_code="DE",
                zone_coding_scheme="Eurostat-C_LOAD/C_UNLOAD",
                commodity_code="GT01",
                commodity_coding_scheme="NST2007",
                tonnage=31000.1,
                period_start=date(2024, 1, 1),
                period_end=date(2025, 1, 1),
            )
            assert store.load_freight_flows([flow], run).inserted_count == 1
            assert store.load_freight_flows([flow], run).skipped_count == 1
            row = connection.execute(
                "SELECT tonnage,monetary_value FROM core.freight_flows "
                "WHERE source_release_id=%s AND source_record_id=%s",
                (release_id, flow.source_record_id),
            ).fetchone()
            assert row[0] == Decimal("31000.1") and row[1] is None
            with pytest.raises(ValueError, match="Existing freight row differs"):
                store.load_freight_flows([flow.model_copy(update={"tonnage": 31000.2})], run)
            bad = flow.model_copy(
                update={"source_record_id": "GT04-test", "destination_zone_code": "FR"}
            )
            with pytest.raises(MissingFreightMapping):
                store.load_freight_flows(
                    [flow.model_copy(update={"source_record_id": "extra"}), bad], run
                )
            assert (
                connection.execute(
                    "SELECT count(*) FROM core.freight_flows WHERE source_release_id=%s",
                    (release_id,),
                ).fetchone()[0]
                == 1
            )
        finally:
            connection.rollback()


@pytest.mark.skipif(
    not os.getenv("DATABASE_URL"), reason="Requires migrated disposable DATABASE_URL"
)
def test_gdacs_event_is_release_scoped_and_idempotent() -> None:
    import psycopg

    manifest = load_manifest(MANIFEST.parent / "gdacs-manifest.yaml").model_copy(deep=True)
    manifest.sources[0].upstream_version += "-test-" + uuid4().hex
    store = PostgresGdacsStore(os.environ["DATABASE_URL"])
    record = NormalizedHazardRecord(
        id=f"{manifest.name}:gdacs:FL:1102757:2",
        type="flood",
        severity=0.25,
        start_at=datetime(2024, 7, 12, 1, tzinfo=UTC),
        end_at=datetime(2024, 7, 22, 1, tzinfo=UTC),
        source="gdacs",
        source_event_id="FL:1102757:2",
        geometry_method="source-geojson",
        confidence=0.3,
        geometry={"type": "Point", "coordinates": [5.404612345678, 51.419112345678]},
    )
    with psycopg.connect(store.database_url) as connection:
        connection.execute("SELECT 1")  # keep nested store transactions disposable

        @contextmanager
        def shared_connection(*_args, **_kwargs):
            with connection.transaction():
                yield connection

        try:
            with patch("psycopg.connect", side_effect=shared_connection):
                assert store.load_hazards([record], manifest).inserted_count == 1
                assert store.load_hazards([record], manifest).skipped_count == 1
                changed = record.model_copy(
                    update={
                        "geometry": {
                            "type": "Point",
                            "coordinates": [5.404612345679, 51.419112345678],
                        }
                    }
                )
                with pytest.raises(ValueError, match="GDACS event changed within release"):
                    store.load_hazards([changed], manifest)
            assert (
                connection.execute(
                    "SELECT count(*) FROM core.hazard_events WHERE source_release_id=%s",
                    (store.release_id,),
                ).fetchone()[0]
                == 1
            )
        finally:
            connection.rollback()

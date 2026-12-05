import json
import os
from contextlib import contextmanager
from unittest.mock import patch
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from backend.app import international as eu
from backend.app.main import create_app
from etl.manifest import load_manifest


@pytest.mark.parametrize(
    "mutation",
    [
        None,
        "reporter",
        "commodity",
        "unit",
        "swapped",
        "duplicate",
        "malformed",
    ],
)
def test_pinned_record_identity(mutation):
    rows = [
        {
            "source_record_id": json.dumps(
                [
                    "road_go_cta_gtt",
                    "A",
                    "TOTAL",
                    "NL",
                    "DE",
                    source,
                    "THS_T",
                    "BE",
                    "2024",
                ]
            ),
            "code": code,
        }
        for source, code in [("GT01", "agriculture"), ("GT04", "food")]
    ]
    if mutation in ("reporter", "commodity", "unit"):
        record = json.loads(rows[0]["source_record_id"])
        index, value = {"reporter": (7, "FR"), "commodity": (5, "GT02"), "unit": (6, "T")}[mutation]
        record[index] = value
        rows[0]["source_record_id"] = json.dumps(record)
    if mutation == "swapped":
        rows[0]["code"], rows[1]["code"] = rows[1]["code"], rows[0]["code"]
    if mutation == "duplicate":
        rows[1]["source_record_id"] = rows[0]["source_record_id"]
    if mutation == "malformed":
        rows[0]["source_record_id"] = "GT01"
    manifest = load_manifest(eu.ROOT / "manifest.yaml")
    if mutation:
        with pytest.raises(LookupError):
            eu.validate_freight_records(rows, manifest)
    else:
        eu.validate_freight_records(rows, manifest)


def test_eu_requires_database_and_has_no_fixture_fallback():
    with patch("backend.app.db.is_configured", return_value=False):
        response = TestClient(create_app()).get("/api/v1/international")
    assert response.status_code == 503


def test_eu_reports_incomplete_context():
    with (
        patch("backend.app.db.is_configured", return_value=True),
        patch.object(eu, "snapshot", side_effect=LookupError("Missing release")),
    ):
        assert TestClient(create_app()).get("/api/v1/international").status_code == 409


@pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason="Requires migrated disposable PostgreSQL")
@pytest.mark.parametrize(
    "damage",
    [
        None,
        "money",
        "zone",
        "mapping",
        "missing",
        "other_period",
        "other_record",
        "swapped_categories",
    ],
)
def test_eu_release_scoped_null_analytics(tmp_path, monkeypatch, damage):
    import psycopg
    from psycopg.rows import dict_row

    from etl.manifest import load_manifest

    originals = eu.ROOT
    for filename in ["manifest.yaml", "gdacs-manifest.yaml", "boundaries.json"]:
        manifest = load_manifest(originals / filename)
        manifest.sources[0].upstream_version += "-test-" + uuid4().hex
        (tmp_path / filename).write_text(manifest.model_dump_json())
    monkeypatch.setattr(eu, "ROOT", tmp_path)
    url = os.environ["DATABASE_URL"].replace("postgresql+psycopg://", "postgresql://", 1)
    with psycopg.connect(url, row_factory=dict_row) as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
        ids = {}
        for code, filename in [
            ("eurostat", "manifest.yaml"),
            ("gdacs", "gdacs-manifest.yaml"),
            ("gisco", "boundaries.json"),
        ]:
            m = load_manifest(tmp_path / filename)
            s = m.sources[0]
            sid = conn.execute(
                """INSERT INTO meta.data_sources(code,name) VALUES (%s,%s) ON CONFLICT(code) DO
                UPDATE SET name=EXCLUDED.name RETURNING id""",
                (code, code),
            ).fetchone()["id"]
            ids[code] = conn.execute(
                """INSERT INTO
                meta.dataset_releases(source_id,provenance_kind,upstream_version,retrieved_at,source_url,sha256,file_size,spatial_scope,temporal_scope,schema_version)
                VALUES (%s,'external',%s,%s,%s,%s,%s,'test','test','test') RETURNING id""",
                (sid, s.upstream_version, s.retrieved_at, s.url, s.sha256, s.file_size),
            ).fetchone()["id"]
        zones = []
        for code in ["NL", "DE"]:
            zones.append(
                conn.execute(
                    """INSERT INTO
                    core.freight_zones(source_release_id,source_record_id,name,geom) VALUES
                    (%s,%s,%s,ST_Multi(ST_GeomFromText('POLYGON((4 50,5 50,5 51,4 51,4
                    50))',4326))) RETURNING id""",
                    (ids["gisco"], code, code),
                ).fetchone()["id"]
            )
        mode = conn.execute("SELECT id FROM core.transport_modes WHERE code='road'").fetchone()[
            "id"
        ]
        flows = []
        for source, code, tonnage in [("GT01", "agriculture", 31000), ("GT04", "food", 13000)]:
            cid = conn.execute(
                """INSERT INTO core.commodities(code,name) VALUES (%s,%s) ON CONFLICT(code) DO
                UPDATE SET name=EXCLUDED.name RETURNING id""",
                (code, code),
            ).fetchone()["id"]
            conn.execute(
                """INSERT INTO
                core.commodity_mappings(source_release_id,coding_scheme,source_code,commodity_id)
                VALUES (%s,'NST2007',%s,%s)""",
                (ids["eurostat"], source, cid),
            )
            flows.append(
                conn.execute(
                    """INSERT INTO
                    core.freight_flows(source_release_id,source_record_id,origin_zone_id,destination_zone_id,commodity_id,transport_mode_id,period_start,period_end,tonnage)
                    VALUES (%s,%s,%s,%s,%s,%s,'2024-01-01','2025-01-01',%s) RETURNING id""",
                    (
                        ids["eurostat"],
                        json.dumps(
                            [
                                "road_go_cta_gtt",
                                "A",
                                "TOTAL",
                                "NL",
                                "DE",
                                source,
                                "THS_T",
                                "BE",
                                "2024",
                            ]
                        ),
                        *zones,
                        cid,
                        mode,
                        tonnage,
                    ),
                ).fetchone()["id"]
            )
        ht = conn.execute(
            """INSERT INTO core.hazard_types(code,name) VALUES ('flood','Flood') ON
            CONFLICT(code) DO UPDATE SET name=EXCLUDED.name RETURNING id"""
        ).fetchone()["id"]
        hid = conn.execute(
            """INSERT INTO
            core.hazard_events(source_release_id,source_record_id,hazard_type_id,start_at,end_at,severity)
            VALUES (%s,'test',%s,'2024-07-12','2024-07-22',0.25) RETURNING id""",
            (ids["gdacs"], ht),
        ).fetchone()["id"]
        conn.execute(
            """INSERT INTO
            core.hazard_geometries(hazard_id,geometry_key,source_release_id,geom,geometry_method,confidence)
            VALUES (%s,'centroid',%s,ST_SetSRID(ST_MakePoint(5,51),4326),'source-geojson',0.3)""",
            (hid, ids["gdacs"]),
        )
        if damage == "money":
            conn.execute(
                """UPDATE core.freight_flows SET
                monetary_value=0,currency_code='EUR',price_basis='test' WHERE id=%s""",
                (flows[0],),
            )
        if damage == "zone":
            conn.execute(
                "UPDATE core.freight_zones SET source_release_id=%s WHERE id=%s",
                (ids["eurostat"], zones[0]),
            )
        if damage == "mapping":
            conn.execute(
                """DELETE FROM core.commodity_mappings WHERE source_release_id=%s AND
                source_code='GT01'""",
                (ids["eurostat"],),
            )
        if damage == "missing":
            conn.execute("DELETE FROM core.freight_flows WHERE id=%s", (flows[0],))
        if damage == "other_period":
            conn.execute(
                """UPDATE core.freight_flows SET
                period_start='2023-01-01',period_end='2024-01-01' WHERE id=%s""",
                (flows[0],),
            )
        if damage == "other_record":
            conn.execute(
                "UPDATE core.freight_flows SET source_record_id=%s WHERE id=%s",
                (
                    json.dumps(
                        [
                            "road_go_cta_gtt",
                            "A",
                            "TOTAL",
                            "NL",
                            "DE",
                            "GT01",
                            "THS_T",
                            "FR",
                            "2024",
                        ]
                    ),
                    flows[0],
                ),
            )
        if damage == "swapped_categories":
            conn.execute(
                """UPDATE core.freight_flows SET commodity_id=CASE
                WHEN id=%s THEN (SELECT commodity_id FROM core.freight_flows WHERE id=%s)
                ELSE (SELECT commodity_id FROM core.freight_flows WHERE id=%s) END
                WHERE id IN (%s,%s)""",
                (flows[0], flows[1], flows[0], *flows),
            )

        class TransactionView:
            def execute(self, sql, params=None):
                if sql.startswith("SET TRANSACTION"):
                    return None
                return conn.execute(sql, params)

        @contextmanager
        def shared():
            yield TransactionView()

        with patch("backend.app.db.connect", shared):
            if damage:
                with pytest.raises(LookupError):
                    eu.snapshot()
            else:
                result = eu.snapshot()
                assert result.total_tonnage == 44000
                assert result.monetary_value is None and result.currency_code is None
                assert result.layers["zones"].total == 2
                assert result.layers["hazards"].total == 1
                hazard = result.layers["hazards"].features[0]["properties"]
                assert hazard["source_code"] == "gdacs"
                assert hazard["start_at"] and hazard["source_record_id"]
                assert result.release_ids["boundaries"] == str(ids["gisco"])
        conn.rollback()

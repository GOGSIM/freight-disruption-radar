import json
from datetime import date
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from backend.app import db
from backend.app.mvp import MapLayer
from etl.manifest import DataPackManifest, load_manifest

PACK = "eu-nl-de-be-2024"
ROOT = Path(__file__).resolve().parents[2] / "contracts/data-packs" / PACK
START, END = date(2024, 1, 1), date(2025, 1, 1)
router = APIRouter(prefix="/api/v1")
EUROSTAT_DIMENSIONS = ("freq", "tra_type", "c_load", "c_unload", "nst07", "unit", "geo", "time")
EUROSTAT_COMMODITIES = {"GT01": "agriculture", "GT04": "food"}


def validate_freight_records(rows, manifest):
    expected = {}
    for source_code, commodity in EUROSTAT_COMMODITIES.items():
        dimensions = []
        for key in EUROSTAT_DIMENSIONS:
            values = manifest.selection.get(key, [])
            if key == "nst07":
                if sorted(values) != sorted(EUROSTAT_COMMODITIES):
                    raise LookupError("NST selection не соответствует проверенному срезу")
                dimensions.append(source_code)
            else:
                if len(values) != 1:
                    raise LookupError("Неоднозначный срез Eurostat в manifest")
                dimensions.append(values[0])
        expected[(manifest.dataset_code, *dimensions)] = commodity
    actual = {}
    for row in rows:
        try:
            record = json.loads(row["source_record_id"])
        except (TypeError, ValueError):
            raise LookupError("Некорректный идентификатор записи Eurostat") from None
        if not isinstance(record, list) or not all(isinstance(value, str) for value in record):
            raise LookupError("Некорректный идентификатор записи Eurostat")
        key = tuple(record)
        if key in actual:
            raise LookupError("Повторная запись Eurostat в закреплённом срезе")
        actual[key] = row["code"]
    if actual != expected:
        raise LookupError("Исходные записи Eurostat или их категории не соответствуют manifest")


class EuCommodity(BaseModel):
    code: str
    name: str
    tonnage: float
    flow_count: int


class EuResponse(BaseModel):
    data_pack: Literal["eu-nl-de-be-2024"] = PACK
    period_start: date = START
    period_end: date = END
    release_ids: dict[str, str]
    total_tonnage: float
    monetary_value: None = None
    currency_code: None = None
    commodities: list[EuCommodity]
    layers: dict[str, MapLayer]
    coverage: str = "NL → DE; перевозки бельгийских операторов, не весь поток NL → DE."
    geometry_note: str = (
        "GDACS: центроиды событий, не контуры наводнений. Пересечение с дорогами не рассчитано."
    )
    risk_available: Literal[False] = False


def release(conn, code, manifest):
    source = manifest.sources[0]
    row = conn.execute(
        """SELECT r.id,r.sha256,r.file_size,r.source_url
        FROM meta.dataset_releases r JOIN meta.data_sources s ON s.id=r.source_id
        WHERE s.code=%s AND r.provenance_kind='external' AND r.upstream_version=%s""",
        (code, source.upstream_version),
    ).fetchone()
    if row is None:
        raise LookupError(f"Не загружен выпуск {code}")
    if (row["sha256"], row["file_size"], row["source_url"]) != (
        source.sha256,
        source.file_size,
        source.url,
    ):
        raise LookupError(f"Выпуск {code} не совпадает с закреплённым источником")
    return row["id"]


def collection(rows):
    return dict(
        type="FeatureCollection",
        features=[
            dict(
                type="Feature",
                geometry=r["geometry"],
                properties={k: v for k, v in r.items() if k != "geometry"},
            )
            for r in rows
        ],
        total=len(rows),
        truncated=False,
    )


def snapshot():
    freight = load_manifest(ROOT / "manifest.yaml")
    hazards = load_manifest(ROOT / "gdacs-manifest.yaml")
    boundaries = DataPackManifest.model_validate_json((ROOT / "boundaries.json").read_text())
    with db.connect() as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        conn.execute("SET LOCAL statement_timeout='30s'")
        fr = release(conn, "eurostat", freight)
        hr = release(conn, "gdacs", hazards)
        zr = release(conn, "gisco", boundaries)
        rows = conn.execute(
            """SELECT f.id,f.source_record_id,f.tonnage,f.monetary_value,
            f.currency_code,f.price_basis,
            c.code,c.name,o.source_release_id AS origin_release,d.source_release_id AS
            destination_release, o.source_record_id AS origin,d.source_record_id AS
            destination FROM core.freight_flows f JOIN core.commodities c ON
            c.id=f.commodity_id JOIN core.transport_modes t ON t.id=f.transport_mode_id JOIN
            core.freight_zones o ON o.id=f.origin_zone_id JOIN core.freight_zones d ON
            d.id=f.destination_zone_id WHERE f.source_release_id=%s AND f.period_start=%s AND
            f.period_end=%s AND t.code='road' ORDER BY c.code,f.id""",
            (fr, START, END),
        ).fetchall()
        validate_freight_records(rows, freight)
        if len(rows) != 2 or {r["code"] for r in rows} != {"agriculture", "food"}:
            raise LookupError(
                "Закреплённый срез GT01/GT04 загружен не полностью или mapping не совпадает"
            )
        for r in rows:
            if (r["origin_release"], r["destination_release"], r["origin"], r["destination"]) != (
                zr,
                zr,
                "NL",
                "DE",
            ):
                raise LookupError("Происхождение зон не соответствует GISCO NL/DE")
            if any(
                r[key] is not None for key in ("monetary_value", "currency_code", "price_basis")
            ):
                raise LookupError("В Eurostat отсутствует денежная оценка; ожидался NULL")
        mappings = conn.execute(
            """SELECT m.source_code,c.code FROM core.commodity_mappings m
            JOIN core.commodities c ON c.id=m.commodity_id
            WHERE m.source_release_id=%s AND m.coding_scheme='NST2007'
            AND m.source_code IN ('GT01','GT04')""",
            (fr,),
        ).fetchall()
        if {r["source_code"]: r["code"] for r in mappings} != {
            "GT01": "agriculture",
            "GT04": "food",
        }:
            raise LookupError("NST mapping не соответствует проверенному сопоставлению")
        zones = conn.execute(
            """SELECT source_record_id AS country_code,name, ST_AsGeoJSON(geom,15)::json AS
            geometry FROM core.freight_zones WHERE source_release_id=%s AND source_record_id
            IN ('NL','DE') ORDER BY source_record_id""",
            (zr,),
        ).fetchall()
        events = conn.execute(
            """SELECT h.id::text AS hazard_id,h.source_record_id,t.code AS hazard_type,
            t.name,s.code AS source_code,
            h.start_at,h.end_at,h.severity,g.geometry_method,g.confidence,
            ST_AsGeoJSON(g.geom,15)::json AS geometry FROM core.hazard_events h JOIN
            core.hazard_types t ON t.id=h.hazard_type_id JOIN core.hazard_geometries g ON
            g.hazard_id=h.id AND g.geometry_key='centroid'
            JOIN meta.dataset_releases r ON r.id=h.source_release_id
            JOIN meta.data_sources s ON s.id=r.source_id WHERE h.source_release_id=%s AND
            g.source_release_id=%s AND h.start_at < %s AND (h.end_at IS NULL OR h.end_at >=
            %s) ORDER BY h.id LIMIT 101""",
            (hr, hr, END, START),
        ).fetchall()
        if not events or len(events) > 100:
            raise LookupError("Набор GDACS отсутствует или превышает лимит отображения")
        return EuResponse(
            release_ids={"freight": str(fr), "hazards": str(hr), "boundaries": str(zr)},
            total_tonnage=sum(r["tonnage"] for r in rows),
            commodities=[
                EuCommodity(code=r["code"], name=r["name"], tonnage=r["tonnage"], flow_count=1)
                for r in rows
            ],
            layers={"zones": collection(zones), "hazards": collection(events)},
        )


@router.get("/international", response_model=EuResponse)
def international():
    if not db.is_configured():
        raise HTTPException(503, "База данных не подключена")
    try:
        return snapshot()
    except LookupError as exc:
        raise HTTPException(409, str(exc)) from None
    except Exception:
        raise HTTPException(503, "Данные EU временно недоступны") from None

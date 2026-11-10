"""Small PostgreSQL repository for the deployed demo API."""

from __future__ import annotations

from contextlib import contextmanager
from typing import Any

from backend.app.settings import psycopg_database_url

EXPECTED_ALEMBIC_VERSION = "202611100001"
FOUNDATION_TABLES = (
    "meta.data_sources",
    "meta.dataset_releases",
    "core.countries",
    "core.regions",
    "core.commodities",
    "core.transport_modes",
    "core.road_nodes",
    "core.road_edges",
    "core.zone_connectors",
    "core.freight_zones",
    "core.freight_flows",
    "analytics.od_route_assignments",
    "analytics.od_route_edges",
    "analytics.scenarios",
    "ml.models",
    "ml.model_runs",
    "ml.prediction_batches",
    "ml.risk_predictions",
    "ml.prediction_explanations",
    "analytics.scenario_edge_overrides",
    "analytics.scenario_results",
    "analytics.route_graph_snapshots",
    "analytics.mv_edge_freight_load",
    "analytics.impact_runs",
    "analytics.hazard_road_impacts",
    "core.hazard_types",
    "core.hazard_events",
    "core.hazard_geometries",
    "app.data_packs",
    "app.freight_summary",
    "app.freight_summary_commodities",
    "app.hazards",
    "app.hazard_exposures",
    "app.hazard_exposure_commodities",
    "app.risk_prediction",
    "app.route_comparison",
)


class DatabaseUnavailable(RuntimeError):
    """Raised when a configured PostgreSQL dependency cannot serve a request."""


def database_url() -> str | None:
    return psycopg_database_url()


def is_configured() -> bool:
    return bool(database_url())


@contextmanager
def connect():
    try:
        import psycopg
        from psycopg.rows import dict_row
    except ModuleNotFoundError as exc:  # pragma: no cover - deployment dependency
        raise RuntimeError("psycopg is required when DATABASE_URL is set") from exc

    with psycopg.connect(database_url(), row_factory=dict_row) as conn:
        yield conn


def _fetch_all(query: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
    try:
        with connect() as conn:
            with conn.cursor() as cur:
                cur.execute(query, params)
                return list(cur.fetchall())
    except DatabaseUnavailable:
        raise
    except Exception as exc:
        raise DatabaseUnavailable("Configured PostgreSQL database is unavailable") from exc


def _fetch_one(query: str, params: tuple[Any, ...] = ()) -> dict[str, Any] | None:
    try:
        with connect() as conn:
            with conn.cursor() as cur:
                cur.execute(query, params)
                return cur.fetchone()
    except DatabaseUnavailable:
        raise
    except Exception as exc:
        raise DatabaseUnavailable("Configured PostgreSQL database is unavailable") from exc


def list_data_packs() -> list[dict[str, Any]]:
    return _fetch_all(
        """
        select id, name, status, graph_version
        from app.data_packs
        order by case status when 'ready' then 0 else 1 end, id
        """
    )


def freight_summary() -> dict[str, Any] | None:
    row = _fetch_one(
        """
        select data_pack, total_tonnage, total_value_usd, flow_count
        from app.freight_summary
        where data_pack = 'dev-mini'
        """
    )
    if row is None:
        return None

    commodities = _fetch_all(
        """
        select code, name, tonnage
        from app.freight_summary_commodities
        where data_pack = %s
        order by tonnage desc, code
        """,
        (row["data_pack"],),
    )
    return {**row, "top_commodities": commodities}


def list_hazards() -> list[dict[str, Any]]:
    return _fetch_all(
        """
        select id, type, severity, start_at, end_at, geometry
        from app.hazards
        order by start_at desc, id
        """
    )


def hazard_detail(hazard_id: str) -> dict[str, Any] | None:
    return _fetch_one(
        """
        select id, type, severity, source, geometry_method, confidence, start_at, end_at
        from app.hazards
        where id = %s
        """,
        (hazard_id,),
    )


def hazard_exposure(hazard_id: str) -> dict[str, Any] | None:
    row = _fetch_one(
        """
        select hazard_id, affected_edge_ids, affected_edge_count, exposed_tonnage, exposed_value_usd
        from app.hazard_exposures
        where hazard_id = %s
        """,
        (hazard_id,),
    )
    if row is None:
        return None

    commodities = _fetch_all(
        """
        select code, tonnage
        from app.hazard_exposure_commodities
        where hazard_id = %s
        order by tonnage desc, code
        """,
        (hazard_id,),
    )
    return {**row, "commodities": commodities}


def risk_prediction() -> dict[str, Any] | None:
    return _fetch_one(
        """
        select entity_type, entity_id, probability, model_version, predicted_at, top_factors
        from app.risk_prediction
        where id = 1
        """
    )


def route_comparison(data_pack: str) -> dict[str, Any] | None:
    row = _fetch_one(
        "select response from app.route_comparison where data_pack = %s",
        (data_pack,),
    )
    if row is None:
        return None
    return row["response"]


def road_features(network_release_id: int, graph_version: str) -> list[dict[str, Any]]:
    return _fetch_all(
        """
        select
            id::text as edge_id,
            osm_way_id::text as osm_way_id,
            road_class,
            ST_AsGeoJSON(geom)::jsonb as geometry
        from core.road_edges
        where network_release_id = %s and graph_version = %s
        order by id
        """,
        (network_release_id, graph_version),
    )


def route_edge_geometries(
    edge_ids: list[int], network_release_id: int, graph_version: str
) -> list[dict[str, Any]]:
    if not edge_ids:
        return []
    return _fetch_all(
        """
        select requested.ordinality, edge.id::text as edge_id,
               ST_AsGeoJSON(edge.geom)::jsonb as geometry
        from unnest(%s::bigint[]) with ordinality as requested(edge_id, ordinality)
        join core.road_edges edge
          on edge.id = requested.edge_id
         and edge.network_release_id = %s
         and edge.graph_version = %s
        order by requested.ordinality
        """,
        (edge_ids, network_release_id, graph_version),
    )


def demo_state() -> dict[str, Any] | None:
    packs = list_data_packs()
    summary = freight_summary()
    risk = risk_prediction()
    route = route_comparison("dev-mini")

    if summary is None or risk is None or route is None:
        return None

    hazards = []
    exposures = []
    for hazard in list_hazards():
        detail = hazard_detail(hazard["id"])
        hazards.append({**hazard, **(detail or {})})
        exposure = hazard_exposure(hazard["id"])
        if exposure is not None:
            exposures.append(exposure)

    return {
        "data_packs": packs,
        "freight_summary": summary,
        "hazards": hazards,
        "hazard_exposures": exposures,
        "risk_prediction": risk,
        "route_comparison": route,
    }


def status() -> dict[str, Any]:
    if not is_configured():
        return {"configured": False, "ok": False, "data_pack_count": None, "error": None}

    try:
        row = _fetch_one("select count(*) as count from app.data_packs")
    except Exception as exc:  # pragma: no cover - deployment diagnostic
        return {
            "configured": True,
            "ok": False,
            "data_pack_count": None,
            "error": f"{type(exc).__name__}: {exc}",
        }

    return {
        "configured": True,
        "ok": True,
        "data_pack_count": row["count"] if row is not None else 0,
        "error": None,
    }


def ready_status() -> dict[str, Any]:
    if not is_configured():
        return {
            "configured": False,
            "ok": False,
            "alembic_version": None,
            "missing_tables": list(FOUNDATION_TABLES),
            "error": "DATABASE_URL is not configured",
        }

    try:
        with connect() as conn:
            with conn.cursor() as cur:
                cur.execute("select version_num from public.alembic_version")
                version_row = cur.fetchone()
                version = version_row["version_num"] if version_row else None

                missing_tables: list[str] = []
                for table_name in FOUNDATION_TABLES:
                    cur.execute("select to_regclass(%s) as relation", (table_name,))
                    row = cur.fetchone()
                    if row is None or row["relation"] is None:
                        missing_tables.append(table_name)

                cur.execute("select 1 from core.transport_modes where code = 'road'")
                has_road_mode = cur.fetchone() is not None
                cur.execute("select postgis_full_version() as version")
                postgis_version = cur.fetchone()["version"]
    except Exception as exc:  # pragma: no cover - deployment diagnostic
        return {
            "configured": True,
            "ok": False,
            "alembic_version": None,
            "missing_tables": list(FOUNDATION_TABLES),
            "error": f"{type(exc).__name__}: {exc}",
        }

    ok = version == EXPECTED_ALEMBIC_VERSION and not missing_tables and has_road_mode
    return {
        "configured": True,
        "ok": ok,
        "alembic_version": version,
        "missing_tables": missing_tables,
        "has_road_mode": has_road_mode,
        "postgis_version": postgis_version,
        "error": None if ok else "Database is not at the expected migration head",
    }


def replace_demo_state(payload: dict[str, Any]) -> dict[str, int]:
    try:
        from psycopg.types.json import Json
    except ModuleNotFoundError as exc:  # pragma: no cover - deployment dependency
        raise RuntimeError("psycopg is required when DATABASE_URL is set") from exc

    data_packs = payload["data_packs"]
    freight_summary_payload = payload["freight_summary"]
    hazards = payload["hazards"]
    hazard_exposures = payload.get("hazard_exposures", [])
    risk_prediction_payload = payload["risk_prediction"]
    route_comparison_payload = payload["route_comparison"]

    with connect() as conn:
        with conn.cursor() as cur:
            cur.execute("delete from app.route_comparison")
            cur.execute("delete from app.risk_prediction")
            cur.execute("delete from app.hazard_exposure_commodities")
            cur.execute("delete from app.hazard_exposures")
            cur.execute("delete from app.hazards")
            cur.execute("delete from app.freight_summary_commodities")
            cur.execute("delete from app.freight_summary")
            cur.execute("delete from app.data_packs")

            for item in data_packs:
                cur.execute(
                    """
                    insert into app.data_packs (id, name, status, graph_version)
                    values (%s, %s, %s, %s)
                    """,
                    (item["id"], item["name"], item["status"], item.get("graph_version")),
                )

            cur.execute(
                """
                insert into app.freight_summary (
                    data_pack,
                    total_tonnage,
                    total_value_usd,
                    flow_count
                )
                values (%s, %s, %s, %s)
                """,
                (
                    freight_summary_payload["data_pack"],
                    freight_summary_payload["total_tonnage"],
                    freight_summary_payload["total_value_usd"],
                    freight_summary_payload["flow_count"],
                ),
            )
            for item in freight_summary_payload["top_commodities"]:
                cur.execute(
                    """
                    insert into app.freight_summary_commodities (data_pack, code, name, tonnage)
                    values (%s, %s, %s, %s)
                    """,
                    (
                        freight_summary_payload["data_pack"],
                        item["code"],
                        item["name"],
                        item["tonnage"],
                    ),
                )

            for item in hazards:
                cur.execute(
                    """
                    insert into app.hazards (
                        id,
                        type,
                        severity,
                        start_at,
                        end_at,
                        source,
                        geometry_method,
                        confidence,
                        geometry
                    )
                    values (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        item["id"],
                        item["type"],
                        item["severity"],
                        item["start_at"],
                        item.get("end_at"),
                        item["source"],
                        item["geometry_method"],
                        item["confidence"],
                        Json(item["geometry"]),
                    ),
                )

            for item in hazard_exposures:
                cur.execute(
                    """
                    insert into app.hazard_exposures (
                        hazard_id,
                        affected_edge_ids,
                        affected_edge_count,
                        exposed_tonnage,
                        exposed_value_usd
                    )
                    values (%s, %s, %s, %s, %s)
                    """,
                    (
                        item["hazard_id"],
                        [int(edge_id) for edge_id in item["affected_edge_ids"]],
                        item["affected_edge_count"],
                        item["exposed_tonnage"],
                        item["exposed_value_usd"],
                    ),
                )
                for commodity in item["commodities"]:
                    cur.execute(
                        """
                        insert into app.hazard_exposure_commodities (hazard_id, code, tonnage)
                        values (%s, %s, %s)
                        """,
                        (item["hazard_id"], commodity["code"], commodity["tonnage"]),
                    )

            cur.execute(
                """
                insert into app.risk_prediction (
                    id,
                    entity_type,
                    entity_id,
                    probability,
                    model_version,
                    predicted_at,
                    top_factors
                )
                values (1, %s, %s, %s, %s, %s, %s)
                """,
                (
                    risk_prediction_payload["entity_type"],
                    risk_prediction_payload["entity_id"],
                    risk_prediction_payload["probability"],
                    risk_prediction_payload["model_version"],
                    risk_prediction_payload["predicted_at"],
                    Json(risk_prediction_payload["top_factors"]),
                ),
            )

            cur.execute(
                """
                insert into app.route_comparison (data_pack, response)
                values (%s, %s)
                """,
                (
                    freight_summary_payload["data_pack"],
                    Json(route_comparison_payload),
                ),
            )

    return {"data_pack_count": len(data_packs), "hazard_count": len(hazards)}


def list_impacts(limit: int = 100) -> list[dict[str, Any]]:
    """Saved run summaries, including completed calculations with zero hits."""
    return _fetch_all(
        """
        SELECT r.id::text AS run_id, h.source_record_id AS event,
               r.hazard_id::text, r.network_release_id::text, r.graph_version,
               r.impact_version, r.method, r.buffer_m, r.computed_at,
               s.provenance_kind,
               count(i.edge_id)::int AS affected_edges,
               coalesce(sum(i.full_edge_length_m),0)::double precision AS length_m
        FROM (SELECT * FROM analytics.impact_runs ORDER BY computed_at DESC,id DESC LIMIT %s) r
        JOIN core.hazard_events h ON h.id=r.hazard_id
        JOIN meta.dataset_releases s ON s.id=h.source_release_id
        LEFT JOIN analytics.hazard_road_impacts i ON i.run_id=r.id
        GROUP BY r.id,h.source_record_id,r.hazard_id,r.network_release_id,r.graph_version,
                 r.impact_version,r.method,r.buffer_m,r.computed_at,s.provenance_kind
        ORDER BY r.computed_at DESC,r.id DESC
        """,
        (limit,),
    )


def exposure_options() -> dict[str, Any]:
    return {
        "freight_periods": _fetch_all("""
            SELECT DISTINCT f.source_release_id::text AS freight_release_id,
                   r.provenance_kind,f.period_start,f.period_end
            FROM core.freight_flows f JOIN meta.dataset_releases r ON r.id=f.source_release_id
            JOIN core.transport_modes m ON m.id=f.transport_mode_id AND m.code='road'
            ORDER BY period_start DESC,period_end DESC,freight_release_id DESC
        """),
        "assignment_versions": _fetch_all("""
            SELECT DISTINCT network_release_id::text,graph_version,assignment_version
            FROM analytics.od_route_assignments
            ORDER BY network_release_id,graph_version,assignment_version
        """),
    }


def route_freight_exposure(
    run_id, freight_release_id, assignment_version, period_start, period_end
):
    # Read metadata and aggregates from one consistent snapshot.
    with connect() as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        context = conn.execute("""
            SELECT EXISTS(SELECT 1 FROM analytics.od_route_assignments a
                WHERE a.network_release_id=r.network_release_id AND a.graph_version=r.graph_version
                  AND a.assignment_version=%s) AS has_assignments,
                (h.start_at < %s::date::timestamp AT TIME ZONE 'UTC'
                 AND (h.end_at IS NULL OR h.end_at >= %s::date::timestamp AT TIME ZONE 'UTC'))
                 AS temporal_overlap
            FROM analytics.impact_runs r JOIN core.hazard_events h ON h.id=r.hazard_id
            WHERE r.id=%s AND EXISTS(SELECT 1 FROM meta.dataset_releases WHERE id=%s)
        """, (assignment_version,period_end,period_start,run_id,freight_release_id)).fetchone()
        if context is None or not context['has_assignments']:
            raise LookupError("Unknown run, freight release or assignment version for this graph")
        rows = conn.execute("""
            SELECT commodity_id::text,commodity,total_flows,assigned_flows,exposed_flows,
                total_tonnage::double precision,exposed_tonnage::double precision
            FROM analytics.freight_exposure(%s,%s,%s,%s,%s)
        """, (run_id,freight_release_id,assignment_version,period_start,period_end)).fetchall()
        return dict(run_id=str(run_id), freight_release_id=str(freight_release_id),
                    assignment_version=assignment_version, period_start=period_start,
                    period_end=period_end, temporal_overlap=context['temporal_overlap'],
                    commodities=rows)

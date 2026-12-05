"""Idempotent synthetic MVP data bootstrap after Alembic and demo seed."""

from __future__ import annotations

import json
from pathlib import Path

from backend.app.settings import psycopg_database_url
from etl.providers.road_graph import RoadGraphProvider
from scripts.assign_od_routes import assign_routes

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "data" / "sample" / "dev-mini" / "manifest.yaml"
HAZARD_ID = "dev-mini:noaa:NWS-2026-09-15-HOU-FLOOD"
ASSIGNMENT_VERSION = "dev-mini-shortest-v1"
BASELINE_PERIOD = ("2025-01-01", "2026-01-01")
EXPOSURE_PERIOD = ("2026-01-01", "2027-01-01")


def seed_synthetic_freight(
    connection, *, release_key: str, period: tuple[str, str], temporal_scope: str
) -> int:
    """Create a versioned synthetic freight release on the dev-mini graph."""
    with connection.cursor() as cursor:
        # INSERT ... ON CONFLICT still draws an identity for an existing source.
        # Repeats must not consume IDs reserved by the pinned graph loader.
        cursor.execute("""
            update meta.data_sources set name='Synthetic dev-mini freight'
            where code='dev-mini-freight' returning id
        """)
        source_row = cursor.fetchone()
        if source_row is None:
            cursor.execute("""
                insert into meta.data_sources(code,name)
                values ('dev-mini-freight','Synthetic dev-mini freight')
                on conflict (code) do update set name=excluded.name returning id
            """)
            source_row = cursor.fetchone()
        source_id = source_row[0]
        cursor.execute("""
            insert into meta.dataset_releases
                (id,source_id,provenance_kind,upstream_version,synthetic_key,
                 spatial_scope,temporal_scope,schema_version)
            values ((select coalesce(max(id),0)+1 from meta.dataset_releases),
                    %s,'synthetic','local-v1',%s,
                    'dev-mini',%s,'synthetic-freight-v1')
            on conflict (source_id,provenance_kind,upstream_version,synthetic_key)
            do update set spatial_scope=excluded.spatial_scope returning id
        """, (source_id, release_key, temporal_scope))
        release_id = cursor.fetchone()[0]
        cursor.execute("""
            select setval(
                pg_get_serial_sequence('meta.dataset_releases', 'id'),
                (select max(id) from meta.dataset_releases)
            )
        """)
        legacy_release = None
        if release_key == "dev-mini-freight-v2":
            cursor.execute("""
                select id from meta.dataset_releases
                where source_id=%s and provenance_kind='synthetic'
                  and upstream_version='local-v1' and synthetic_key='dev-mini-freight-v1'
            """, (source_id,))
            legacy_release = cursor.fetchone()
            if legacy_release is None:
                raise ValueError("The approved dev-mini freight baseline is missing")
        zones = {}
        for code, lon, lat in (("origin", -95.4, 29.75),
                               ("destination", -95.34, 29.75),
                               ("middle", -95.38, 29.75),
                               ("impact", -95.36, 29.75)):
            zone_release_id = legacy_release[0] if legacy_release else release_id
            if not legacy_release:
                cursor.execute("""
                    insert into core.freight_zones(source_release_id,source_record_id,name,geom)
                    values (%s,%s,%s,ST_Multi(ST_MakeEnvelope(%s,%s,%s,%s,4326)))
                    on conflict (source_release_id,source_record_id) do nothing
                """, (release_id, code, code, lon-.001, lat-.001, lon+.001, lat+.001))
            cursor.execute("""
                select id from core.freight_zones
                where source_release_id=%s and source_record_id=%s
            """, (zone_release_id, code))
            saved_zone = cursor.fetchone()
            if saved_zone is None:
                raise ValueError(f"Missing published dev-mini freight zone: {code}")
            zones[code] = saved_zone[0]
        for code, node in (("origin", 1), ("destination", 6),
                           ("middle", 2), ("impact", 3)):
            cursor.execute("""
                select road_node_id,status,validated
                from core.zone_connectors
                where zone_id=%s and network_release_id=1 and graph_version='dev-mini-v1'
            """, (zones[code],))
            saved = cursor.fetchone()
            if saved is not None:
                if tuple(saved) != (node, "resolved", True):
                    raise ValueError(
                        "Published dev-mini connector differs; use a new graph version"
                    )
                continue
            cursor.execute("""
                insert into core.zone_connectors
                    (zone_id,network_release_id,graph_version,road_node_id,
                     method,connector_distance_m,status,validated)
                values (%s,1,'dev-mini-v1',%s,'manual',0,'resolved',true)
            """, (zones[code], node))
        cursor.execute("select id from core.transport_modes where code='road'")
        mode_id = cursor.fetchone()[0]
        for code, name, origin, destination, tonnage, value in (
            ("food", "Food", "origin", "destination", 90000, 144000000),
            ("chem", "Chemicals", "middle", "impact", 60000, 96000000),
        ):
            cursor.execute("""
                insert into core.commodities(code,name) values (%s,%s)
                on conflict (code) do update set name=excluded.name returning id
            """, (code, name))
            commodity_id = cursor.fetchone()[0]
            cursor.execute("""
                insert into core.freight_flows
                    (source_release_id,source_record_id,origin_zone_id,destination_zone_id,
                     commodity_id,transport_mode_id,period_start,period_end,tonnage,
                     monetary_value,currency_code,price_basis)
                values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'USD','synthetic')
                on conflict (source_release_id,source_record_id) do nothing
            """, (release_id, code, zones[origin], zones[destination],
                  commodity_id, mode_id, *period,
                  tonnage, value))
    return release_id


def main() -> int:
    database_url = psycopg_database_url()
    if not database_url:
        raise RuntimeError("DATABASE_URL is required for MVP bootstrap")

    road_provider = RoadGraphProvider(manifest_path=MANIFEST, database_url=database_url)
    result = road_provider.run()
    if not result.validation.ok or road_provider.snapshot is None:
        issues = "; ".join(issue.message for issue in result.validation.issues)
        raise RuntimeError(f"dev-mini road bootstrap failed: {issues}")

    try:
        import psycopg
    except ModuleNotFoundError as exc:  # pragma: no cover - container dependency
        raise RuntimeError("psycopg is required for MVP bootstrap") from exc

    polygon = {
        "type": "Polygon",
        "coordinates": [
            [
                [-95.382, 29.745],
                [-95.358, 29.745],
                [-95.358, 29.755],
                [-95.382, 29.755],
                [-95.382, 29.745],
            ]
        ],
    }
    with psycopg.connect(database_url) as connection:
        with connection.cursor() as cursor:
            # The graph loader inserts its pinned source ID explicitly, which
            # does not advance PostgreSQL's identity sequence. Synchronize before
            # future source inserts, preserving an already advanced counter.
            cursor.execute('LOCK TABLE meta.data_sources IN SHARE ROW EXCLUSIVE MODE')
            cursor.execute("""
                select setval(
                    pg_get_serial_sequence('meta.data_sources', 'id'),
                    greatest((select max(id) from meta.data_sources),
                             (select last_value from meta.data_sources_id_seq))
                )
            """)
            cursor.execute(
                """
                insert into core.hazard_types(code, name)
                values ('flood', 'Flood')
                on conflict (code) do update set name=excluded.name
                returning id
                """
            )
            hazard_type_id = cursor.fetchone()[0]
            cursor.execute(
                """
                insert into core.hazard_events(
                    source_release_id, source_record_id, hazard_type_id,
                    start_at, end_at, severity
                ) values (1, %s, %s, '2026-09-15T12:00:00Z',
                          '2026-09-16T12:00:00Z', 0.81)
                on conflict (source_release_id, source_record_id) do update set
                    hazard_type_id=excluded.hazard_type_id,
                    start_at=excluded.start_at,
                    end_at=excluded.end_at,
                    severity=excluded.severity
                returning id
                """,
                (HAZARD_ID, hazard_type_id),
            )
            hazard_id = cursor.fetchone()[0]
            cursor.execute(
                """
                insert into core.hazard_geometries(
                    hazard_id, geometry_key, source_release_id, geom,
                    geometry_method, geometry_parameters, confidence
                ) values (
                    %s, 'bbox', 1, ST_SetSRID(ST_GeomFromGeoJSON(%s), 4326),
                    'bbox', '{}'::jsonb, 0.72
                )
                on conflict (hazard_id, geometry_key) do update set
                    geom=excluded.geom,
                    geometry_method=excluded.geometry_method,
                    geometry_parameters=excluded.geometry_parameters,
                    confidence=excluded.confidence
                """,
                (hazard_id, json.dumps(polygon)),
            )
            cursor.execute(
                """
                select analytics.refresh_impacts(
                    %s, 1, 'dev-mini-v1', 'intersects-v1', 'intersects', 0
                )
                """,
                (hazard_id,),
            )
            run_id = cursor.fetchone()[0]
            cursor.execute(
                "select count(*) from analytics.hazard_road_impacts where run_id=%s",
                (run_id,),
            )
            affected_edges = cursor.fetchone()[0]
            cursor.execute("select count(*) from app.freight_summary where data_pack='dev-mini'")
            if cursor.fetchone()[0] != 1:
                raise RuntimeError("existing dev demo freight seed was not applied")

    with psycopg.connect(database_url) as connection:
        baseline_release_id = seed_synthetic_freight(
            connection, release_key="dev-mini-freight-v1",
            period=BASELINE_PERIOD, temporal_scope="2025",
        )
    assign_routes(road_provider.snapshot.network_release_id,
                  road_provider.snapshot.graph_version,
                  ASSIGNMENT_VERSION, baseline_release_id)

    with psycopg.connect(database_url) as connection:
        freight_release_id = seed_synthetic_freight(
            connection, release_key="dev-mini-freight-v2",
            period=EXPOSURE_PERIOD, temporal_scope="2026",
        )
    assign_routes(road_provider.snapshot.network_release_id,
                  road_provider.snapshot.graph_version,
                  ASSIGNMENT_VERSION, freight_release_id)

    print(
        "MVP bootstrap ok: "
        f"graph={road_provider.snapshot.graph_version} "
        f"hazard={HAZARD_ID} run={run_id} affected_edges={affected_edges} "
        f"freight_release={freight_release_id}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

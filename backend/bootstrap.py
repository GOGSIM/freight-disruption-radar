"""Idempotent synthetic MVP data bootstrap after Alembic and demo seed."""

from __future__ import annotations

import json
from pathlib import Path

from backend.app.settings import psycopg_database_url
from etl.providers.road_graph import RoadGraphProvider

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "data" / "sample" / "dev-mini" / "manifest.yaml"
HAZARD_ID = "dev-mini:noaa:NWS-2026-09-15-HOU-FLOOD"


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

    print(
        "MVP bootstrap ok: "
        f"graph={road_provider.snapshot.graph_version} "
        f"hazard={HAZARD_ID} run={run_id} affected_edges={affected_edges}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

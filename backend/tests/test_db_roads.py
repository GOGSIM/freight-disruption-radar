from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from backend.app import db

pytestmark = pytest.mark.skipif(
    not os.getenv("DATABASE_URL"), reason="DATABASE_URL is required for PostGIS road tests"
)


def test_postgis_and_week4_tables_are_migrated() -> None:
    ready = db.ready_status()
    assert ready["ok"], ready
    assert "POSTGIS" in ready["postgis_version"].upper()
    row = db._fetch_one(
        """
        select count(*) as nodes,
               (select count(*) from core.road_edges) as edges,
               (select count(*) from core.zone_connectors) as connectors
        from core.road_nodes
        """
    )
    assert row == {"nodes": 350, "edges": 529, "connectors": 0}


def test_ordered_route_geometry_is_read_from_postgis_edges() -> None:
    root = Path(__file__).resolve().parents[2]
    expected = json.loads(
        (root / "data/sample/osm-houston-downtown/expected-route.json").read_text(
            encoding="utf-8"
        )
    )
    edge_ids = [int(value) for value in expected["edge_ids"]]
    rows = db.route_edge_geometries(
        edge_ids, 2026101201, "osm-houston-downtown-20261012"
    )
    assert [row["edge_id"] for row in rows] == expected["edge_ids"]
    assert all(row["geometry"]["type"] == "LineString" for row in rows)


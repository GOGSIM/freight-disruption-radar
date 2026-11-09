"""Rollback-only EU snapshot persistence test in the migrated CI database."""

from __future__ import annotations

import json
import os
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason="PostGIS is required")


def test_eu_snapshot_repeat_immutability_and_postgis_geometry(monkeypatch):
    import psycopg
    from psycopg.rows import tuple_row

    from backend.app import db
    from etl.manifest import load_manifest
    from etl.providers.road_graph import RoadGraphPostgresStore, load_road_graph_snapshot

    path = Path(__file__).resolve().parents[2] / "data/sample/eu-osm-offline/manifest.yaml"
    snapshot, manifest = load_road_graph_snapshot(path), load_manifest(path)
    expected = json.loads(path.with_name("expected-route.json").read_text(encoding="utf-8"))
    connection = psycopg.connect(
        os.environ["DATABASE_URL"].replace("postgresql+psycopg://", "postgresql://")
    )

    @contextmanager
    def transactional_connection(*args, **kwargs):
        old_factory = connection.row_factory
        connection.row_factory = kwargs.get("row_factory", tuple_row)
        try:
            yield connection
        finally:
            connection.row_factory = old_factory

    monkeypatch.setattr(psycopg, "connect", transactional_connection)
    try:
        store = RoadGraphPostgresStore(os.environ["DATABASE_URL"])
        first = store.replace_snapshot(snapshot, manifest)
        assert first.inserted_count == snapshot.node_count + snapshot.edge_count
        second = store.replace_snapshot(snapshot, manifest)
        assert second.skipped_count == snapshot.node_count + snapshot.edge_count
        rows = db.route_edge_geometries(
            [int(e) for e in expected["edge_ids"]],
            snapshot.network_release_id,
            snapshot.graph_version,
        )
        assert [row["edge_id"] for row in rows] == expected["edge_ids"]
        edge_map = {str(e.edge_id): e for e in snapshot.edges}
        for row in rows:
            assert row["geometry"]["coordinates"] == [
                list(p) for p in edge_map[row["edge_id"]].geometry
            ]
        modified = replace(
            snapshot,
            edges=(
                snapshot.edges[0].model_copy(
                    update={"distance_m": snapshot.edges[0].distance_m + 1}
                ),
                *snapshot.edges[1:],
            ),
        )
        with pytest.raises(ValueError, match="differs"):
            store.replace_snapshot(modified, manifest)
    finally:
        connection.rollback()
        connection.close()

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(
    importlib.util.find_spec("freight_router_py") is None,
    reason="freight_router_py must be built for the native vertical-slice test",
)


def test_fastapi_routes_real_osm_snapshot_through_native_router() -> None:
    from fastapi.testclient import TestClient

    from backend.app.main import create_app

    root = Path(__file__).resolve().parents[2]
    expected = json.loads(
        (root / "data/sample/osm-houston-downtown/expected-route.json").read_text(
            encoding="utf-8"
        )
    )
    client = TestClient(create_app())

    response = client.post(
        "/api/v1/routes/compare",
        json={
            "data_pack": expected["data_pack"],
            "origin_node_id": expected["origin_node_id"],
            "destination_node_id": expected["destination_node_id"],
        },
    )

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["graph_version"] == "osm-houston-downtown-20261012"
    assert payload["shortest"]["edge_ids"] == expected["edge_ids"]
    assert payload["shortest"]["distance_m"] == pytest.approx(expected["distance_m"], abs=0.01)
    assert len(payload["shortest"]["geometry"]["coordinates"]) == len(expected["edge_ids"]) + 1
    assert payload["safest"]["status"] == "unavailable"

    roads = client.get(
        "/api/v1/roads", params={"data_pack": "osm-houston-downtown"}
    )
    assert roads.status_code == 200, roads.text
    road_payload = roads.json()
    assert road_payload["graph_version"] == payload["graph_version"]
    assert len(road_payload["features"]) == 529
    assert all(isinstance(item["properties"]["edge_id"], str) for item in road_payload["features"])


def test_unknown_data_pack_never_falls_back_to_fixture() -> None:
    from fastapi.testclient import TestClient

    from backend.app.main import create_app

    client = TestClient(create_app())
    response = client.post(
        "/api/v1/routes/compare",
        json={
            "data_pack": "typo-pack",
            "origin_node_id": "1",
            "destination_node_id": "6",
        },
    )
    assert response.status_code == 404


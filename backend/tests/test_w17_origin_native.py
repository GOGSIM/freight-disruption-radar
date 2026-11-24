"""Compiled C++ bbox regression. No DB, fixture transport or public geocoder."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

pytest.importorskip("freight_router_py")

from backend.app.endpoint_policy import EndpointPolicy
from backend.app.main import create_app
from backend.app.routing import RouterRegistry

ROOT = Path(__file__).resolve().parents[2]


def test_native_route_uses_nodes_and_edges_outside_original_coordinate_bbox():
    registry = RouterRegistry.from_data_packs(
        {"dev-mini": ROOT / "data/sample/dev-mini/manifest.yaml"}
    )
    policy = EndpointPolicy(
        data_pack="dev-mini",
        graph_version="dev-mini-v1",
        network_release_id="1",
        version="test-original-bbox-v1",
        bbox=(-95.3999, 29.75, -95.3401, 29.751),
        max_snap_distance_m=100,
    )
    app = create_app(router_registry=registry, endpoint_policies={"dev-mini": policy})
    request = {
        "data_pack": "dev-mini",
        "origin": {"lat": 29.75, "lon": -95.3999},
        "destination": {"lat": 29.75, "lon": -95.3401},
    }
    with TestClient(app) as client:
        response = client.post("/api/v1/routes/compare", json=request)
        assert response.status_code == 200
        route = response.json()["shortest"]
        assert route["edge_ids"] == ["101", "103", "105"]
        assert route["distance_m"] == 3000
        assert route["geometry"]["coordinates"][0][0] < policy.bbox[0]
        assert route["geometry"]["coordinates"][-1][0] > policy.bbox[2]
        request["origin"]["lon"] = -95.4
        response = client.post("/api/v1/routes/compare", json=request)
        assert response.status_code == 422
        assert (
            response.json()["error"]["details"]["resolution"]["origin"]["reason"]["code"]
            == "outside_coverage"
        )

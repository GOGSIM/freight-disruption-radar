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


def test_default_frontend_request_reaches_native_risk_aware_routing() -> None:
    """Exercise the REST request with committed synthetic features and native search.

    Fixed inference probabilities isolate request wiring from model training.
    This regression test is not a claim of real-data model acceptance.
    """
    from fastapi.testclient import TestClient

    from backend.app.main import create_app
    from ml.inference.service import JsonFeatureRepository, RiskModelService

    class FixedProbabilityBundle:
        model_version = "frontend-request-test-v1"
        feature_schema_version = "risk-features-v1"

        def predict_probabilities(self, rows):
            return [0.95 for _row in rows]

    root = Path(__file__).resolve().parents[2]
    payload = json.loads((root / "contracts/examples/route-request.json").read_text(encoding="utf-8"))
    app = create_app()
    from backend.app.endpoint_policy import EndpointPolicy

    app.state.router_registry.endpoint_policies = {"dev-mini": EndpointPolicy(
        data_pack="dev-mini", graph_version="dev-mini-v1", network_release_id="1",
        version="test-frontend-snap-v1", bbox=(-95.41,29.74,-95.33,29.78),
        max_snap_distance_m=100,
    )}
    app.state.risk_service = RiskModelService(
        FixedProbabilityBundle(),
        JsonFeatureRepository(root / "data/sample/dev-mini/ml/risk-features-v1.json"),
    )
    with TestClient(app) as client:
        response = client.post("/api/v1/routes/compare", json=payload)
        assert response.status_code == 200, response.text
        result = response.json()
        assert result["risk_version"] == "frontend-request-test-v1"
        assert result["shortest"]["edge_ids"] == ["101", "103", "105"]
        assert result["safest"]["status"] == "ok"
        assert result["safest"]["edge_ids"] == ["107", "109", "111"]
        assert result["safest"]["weighted_risk"] < result["shortest"]["weighted_risk"]

        payload["risk_context"]["risk_lambda"] = 0
        response = client.post("/api/v1/routes/compare", json=payload)
        assert response.status_code == 200, response.text
        result = response.json()
        assert result["safest"] == result["shortest"]


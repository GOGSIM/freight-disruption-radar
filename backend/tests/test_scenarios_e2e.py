"""Disposable Compose test for the complete Scenario API vertical slice."""

from __future__ import annotations

import importlib.util
import os

import pytest
from fastapi.testclient import TestClient
from datetime import UTC, datetime

from backend.app.main import create_app
from ml.inference.service import EdgeRiskPrediction, RiskPredictionBatch

pytestmark = pytest.mark.skipif(
    not os.getenv("DATABASE_URL")
    or os.getenv("SCENARIO_WRITE_ENABLED") != "1"
    or importlib.util.find_spec("freight_router_py") is None,
    reason="Scenario E2E requires local Compose DB, enabled API and native module",
)


def test_block_save_compare_read_and_baseline_isolation():
    with TestClient(create_app()) as client:
        graph_version = client.get("/api/v1/roads?data_pack=dev-mini").json()["graph_version"]
        selected = client.post("/api/v1/scenarios/resolve-edges", json={
            "data_pack": "dev-mini", "graph_version": graph_version, "edge_ids": ["101"],
        })
        assert selected.status_code == 200, selected.text
        identity = selected.json()
        created = client.post("/api/v1/scenarios", json={
            "name": "Block edge 101", **{k: identity[k] for k in
                ("data_pack", "graph_version", "network_release_id")},
            "overrides": [{"edge_id": "101", "blocked": True}],
        })
        assert created.status_code == 201, created.text
        scenario_id = created.json()["id"]
        request = {
            "data_pack": "dev-mini", "origin_node_id": "1", "destination_node_id": "6",
        }
        before = client.post("/api/v1/routes/compare", json=request)
        scenario = client.post("/api/v1/routes/compare", json={
            **request, "scenario_id": scenario_id,
        })
        after = client.post("/api/v1/routes/compare", json=request)
        assert before.status_code == scenario.status_code == after.status_code == 200
        assert before.json() == after.json()
        assert before.json()["shortest"]["edge_ids"] == ["101", "103", "105"]
        assert scenario.json()["shortest"]["edge_ids"] == ["107", "109", "111"]
        result_id = scenario.headers["X-Scenario-Result-ID"]
        stored = client.get(f"/api/v1/scenarios/{scenario_id}/results/{result_id}")
        assert stored.status_code == 200
        assert stored.json()["response"] == scenario.json()


def test_invalid_scenario_requests_and_unreachable_result():
    with TestClient(create_app()) as client:
        graph_version = client.get("/api/v1/roads?data_pack=dev-mini").json()["graph_version"]
        identity = client.post("/api/v1/scenarios/resolve-edges", json={
            "data_pack": "dev-mini", "graph_version": graph_version,
            "edge_ids": ["101", "107"],
        }).json()
        graph = {k: identity[k] for k in
                 ("data_pack", "graph_version", "network_release_id")}
        assert client.post("/api/v1/scenarios", json={
            "name": "wrong graph", **graph, "graph_version": "old",
            "overrides": [{"edge_id": "101", "blocked": True}],
        }).status_code == 409
        assert client.post("/api/v1/scenarios", json={
            "name": "duplicate", **graph,
            "overrides": [{"edge_id": "101", "blocked": True}] * 2,
        }).status_code == 422
        created = client.post("/api/v1/scenarios", json={
            "name": "No exit", **{k: identity[k] for k in
                ("data_pack", "graph_version", "network_release_id")},
            "overrides": [
                {"edge_id": "101", "blocked": True},
                {"edge_id": "107", "blocked": True},
            ],
        })
        assert created.status_code == 201, created.text
        scenario_id = created.json()["id"]
        result = client.post("/api/v1/routes/compare", json={
            "data_pack": "dev-mini", "origin_node_id": "1",
            "destination_node_id": "6", "scenario_id": scenario_id,
        })
        assert result.status_code == 404
        assert result.headers["X-Scenario-Result-ID"]
        stored = client.get(
            f"/api/v1/scenarios/{scenario_id}/results/{result.headers['X-Scenario-Result-ID']}"
        )
        assert stored.json()["status"] == "unreachable"


def test_manual_risk_override_uses_verified_dev_mini_context():
    class FakeRiskService:
        def predict(self, **kwargs):
            return RiskPredictionBatch(
                hazard_id=kwargs["hazard_id"], data_pack=kwargs["data_pack"],
                graph_version=kwargs["graph_version"], impact_version=kwargs["impact_version"],
                feature_schema_version="risk-features-v1", model_version="test-model-v1",
                predicted_at=datetime.now(UTC),
                edge_risks=[
                    EdgeRiskPrediction(edge_id=str(edge), probability=0.1)
                    for edge in (101, 103, 105, 107, 109, 111)
                ],
            )

    app = create_app()
    app.state.risk_service = FakeRiskService()
    with TestClient(app) as client:
        identity = client.post("/api/v1/scenarios/resolve-edges", json={
            "data_pack": "dev-mini", "graph_version": "dev-mini-v1", "edge_ids": ["103"],
        }).json()
        created = client.post("/api/v1/scenarios", json={
            "name": "High risk", **{k: identity[k] for k in
                ("data_pack", "graph_version", "network_release_id")},
            "overrides": [{"edge_id": "103", "risk_override": 1.0}],
        })
        assert created.status_code == 201, created.text
        scenario_id = created.json()["id"]
        request = {
            "data_pack": "dev-mini", "origin_node_id": "1", "destination_node_id": "6",
            "scenario_id": scenario_id,
        }
        assert client.post("/api/v1/routes/compare", json=request).status_code == 422
        result = client.post("/api/v1/routes/compare", json={
            **request, "risk_context": {
                "hazard_id": "test-hazard", "impact_version": "test-impact", "risk_lambda": 2,
            },
        })
        assert result.status_code == 200, result.text
        assert result.json()["risk_version"] == "test-model-v1"
        assert result.json()["shortest"]["edge_ids"] == ["101", "103", "105"]
        assert result.json()["safest"]["edge_ids"] == ["107", "109", "111"]


def test_polygon_resolution_selects_intersected_directed_edges():
    with TestClient(create_app()) as client:
        roads = client.get("/api/v1/roads?data_pack=dev-mini").json()
        edge = next(f for f in roads["features"] if f["properties"]["edge_id"] == "101")
        lon, lat = edge["geometry"]["coordinates"][0]
        delta = 0.00001
        ring = [
            [lon-delta, lat-delta], [lon+delta, lat-delta],
            [lon+delta, lat+delta], [lon-delta, lat+delta],
            [lon-delta, lat-delta],
        ]
        result = client.post("/api/v1/scenarios/resolve-edges", json={
            "data_pack": "dev-mini", "graph_version": roads["graph_version"],
            "polygon": {"type": "Polygon", "coordinates": [ring]},
        })
        assert result.status_code == 200, result.text
        assert "101" in result.json()["edge_ids"]
        ring[2] = ring[1]
        assert client.post("/api/v1/scenarios/resolve-edges", json={
            "data_pack": "dev-mini", "graph_version": roads["graph_version"],
            "polygon": {"type": "Polygon", "coordinates": [ring, ring]},
        }).status_code == 422
        assert client.post("/api/v1/scenarios/resolve-edges", json={
            "data_pack": "dev-mini", "graph_version": roads["graph_version"],
            "edge_ids": ["101"],
        }, headers={"Origin": "https://example.invalid"}).status_code == 403

"""Disposable Compose: real PostgreSQL features, trusted synthetic artifact and native.

No storage or inference doubles. This is engineering acceptance of the published
dev-mini artifact, not final registry/calibration/SHAP or scientific EU acceptance.
"""

import importlib.util
import os

import pytest
from fastapi.testclient import TestClient

from backend.app.main import create_app

pytestmark = pytest.mark.skipif(
    not os.getenv("DATABASE_URL")
    or not os.getenv("RISK_ARTIFACT_DIR")
    or os.getenv("SCENARIO_WRITE_ENABLED") != "1"
    or importlib.util.find_spec("freight_router_py") is None,
    reason="W12 persisted E2E requires disposable Compose DB/artifact/native",
)
PATH = "/api/v1/routes/compare-diagnostics"
REQUEST = {
    "data_pack": "dev-mini",
    "origin_node_id": "1",
    "destination_node_id": "6",
    "risk_context": {
        "hazard_id": "dev-mini:noaa:NWS-2026-09-15-HOU-FLOOD",
        "impact_version": "intersects-v1",
        "risk_lambda": 2,
    },
}


def publish(client, overrides):
    identity = client.post(
        "/api/v1/scenarios/resolve-edges",
        json={
            "data_pack": "dev-mini",
            "graph_version": "dev-mini-v1",
            "edge_ids": [e["edge_id"] for e in overrides],
        },
    )
    assert identity.status_code == 200, identity.text
    body = {k: identity.json()[k] for k in ("data_pack", "graph_version", "network_release_id")}
    saved = client.post(
        "/api/v1/scenarios", json={**body, "name": "W12 persisted", "overrides": overrides}
    )
    assert saved.status_code == 201, saved.text
    return saved.json()["id"]


def test_real_ml_block_prediction_once_and_immutable_persisted_pair(monkeypatch):
    app = create_app()
    predict = app.state.risk_service.predict
    calls = []

    def observed(**context):
        batch = predict(**context)
        calls.append(batch.model_dump(mode="json"))
        return batch

    monkeypatch.setattr(app.state.risk_service, "predict", observed)
    with TestClient(app) as client:
        sid = publish(client, [{"edge_id": "107", "blocked": True}])
        response = client.post(PATH, json={**REQUEST, "scenario_id": sid})
        assert response.status_code == 200, response.text
        result = response.json()
        assert len(calls) == 1
        assert result["context"]["model_version"] == calls[0]["model_version"]
        assert result["baseline"]["comparison"]["safest"]["edge_ids"] == ["107", "109", "111"]
        assert result["scenario"]["comparison"]["safest"]["edge_ids"] == ["101", "103", "105"]
        assert result["baseline"]["comparison"]["shortest"]["edge_ids"] == ["101", "103", "105"]
        assert all(s["model_risk"] is not None for s in result["scenario"]["segments"]["safest"])
        result_id = response.headers["X-Scenario-Result-ID"]
        stored = client.get(f"/api/v1/scenarios/{sid}/results/{result_id}")
        assert stored.status_code == 200 and stored.json()["response"] == result
        assert len(calls) == 1
        ordinary = client.post(PATH, json=REQUEST)
        assert ordinary.status_code == 200, ordinary.text
        assert ordinary.json()["baseline"] == result["baseline"]


def test_real_ml_explicit_zero_keeps_model_probabilities_separate():
    with TestClient(create_app()) as client:
        sid = publish(client, [{"edge_id": str(e), "risk_override": 0} for e in (101, 103, 105)])
        response = client.post(PATH, json={**REQUEST, "scenario_id": sid})
        assert response.status_code == 200, response.text
        result = response.json()
        assert result["scenario"]["comparison"]["safest"]["edge_ids"] == ["101", "103", "105"]
        assert result["scenario"]["comparison"]["safest"]["weighted_risk"] == 0
        assert any(s["model_risk"] > 0 for s in result["scenario"]["segments"]["safest"])
        assert all(
            s["source"] == "scenario" and s["effective_risk"] == 0
            for s in result["scenario"]["segments"]["safest"]
        )


def test_persisted_unreachable_and_zero_route_have_no_invented_trace():
    with TestClient(create_app()) as client:
        sid = publish(client, [{"edge_id": str(e), "blocked": True} for e in (101, 107)])
        response = client.post(PATH, json={**REQUEST, "scenario_id": sid})
        assert response.status_code == 200, response.text
        assert response.json()["scenario"]["status"] == "unreachable"
        assert response.json()["scenario"]["segments"] == {"shortest": [], "safest": []}
        rid = response.headers["X-Scenario-Result-ID"]
        stored = client.get(f"/api/v1/scenarios/{sid}/results/{rid}").json()
        assert stored["status"] == "unreachable" and stored["response"] == response.json()
        zero = client.post(PATH, json={**REQUEST, "destination_node_id": "1"})
        assert zero.status_code == 200, zero.text
        assert zero.json()["baseline"]["segments"] == {"shortest": [], "safest": []}
        assert zero.json()["baseline"]["comparison"]["shortest"]["geometry"] is None

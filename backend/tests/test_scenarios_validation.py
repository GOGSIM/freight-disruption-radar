"""Request validation for the Scenario API without a database dependency."""

from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.app import scenarios


def test_risk_override_requires_json_number():
    app = FastAPI()
    app.include_router(scenarios.router)
    snapshot = SimpleNamespace(
        graph_version="dev-mini-v1",
        network_release_id=1,
        edges=[SimpleNamespace(edge_id=101)],
    )
    base = {
        "name": "Risk test", "data_pack": "dev-mini",
        "graph_version": "dev-mini-v1", "network_release_id": 1,
    }
    created = []

    def save(payload):
        created.append(payload)
        return {"id": str(uuid4()), "created_at": datetime.now(UTC), **payload}

    with (
        patch.object(scenarios, "_enabled"),
        patch.object(scenarios, "_snapshot", return_value=snapshot),
        patch.object(scenarios.scenario_store, "create_scenario", side_effect=save),
        TestClient(app) as client,
    ):
        for invalid in (True, False, "0", "1", "0.5"):
            response = client.post("/api/v1/scenarios", json={
                **base, "overrides": [{"edge_id": "101", "risk_override": invalid}],
            })
            assert response.status_code == 422, (invalid, response.text)
        assert created == []

        for valid in (0, 1):
            response = client.post("/api/v1/scenarios", json={
                **base, "overrides": [{"edge_id": "101", "risk_override": valid}],
            })
            assert response.status_code == 201, (valid, response.text)
            assert response.json()["overrides"][0]["risk_override"] == valid
    assert len(created) == 2

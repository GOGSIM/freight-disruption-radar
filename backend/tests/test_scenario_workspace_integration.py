"""Consumer contract against P3's API + real W11 C++; storage double, not DB acceptance.

Until PR #41 is integrated this suite is explicitly skipped. SQL/Compose acceptance
belongs to the combined delivery, not to this in-memory persistence adapter.
"""

from datetime import UTC, datetime
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from backend.app import db, routing
from backend.app.main import create_app
from ml.inference.service import EdgeRiskPrediction, RiskPredictionBatch

pytest.importorskip("freight_router_py")
scenarios = pytest.importorskip(
    "backend.app.scenarios", reason="Requires participant 3 Scenario API (#41)"
)


@pytest.fixture
def scenario_client(monkeypatch):
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("SCENARIO_WRITE_ENABLED", "1")
    monkeypatch.setenv("ROUTING_GEOMETRY_SOURCE", "file")
    monkeypatch.setattr(db, "is_configured", lambda: True)
    records, results, calls = {}, {}, []

    def create(payload):
        record = {**payload, "id": str(uuid4()), "created_at": datetime.now(UTC)}
        records[record["id"]] = record
        return record

    def save(scenario_id, status, graph_version, risk_version, request, response):
        result_id = str(uuid4())
        results[(scenario_id, result_id)] = {
            "id": result_id,
            "scenario_id": scenario_id,
            "status": status,
            "graph_version": graph_version,
            "risk_version": risk_version,
            "request": request,
            "response": response,
            "created_at": datetime.now(UTC),
        }
        return result_id

    monkeypatch.setattr(scenarios.scenario_store, "create_scenario", create)
    monkeypatch.setattr(scenarios.scenario_store, "get_scenario", records.get)
    monkeypatch.setattr(scenarios.scenario_store, "save_result", save)
    monkeypatch.setattr(scenarios.scenario_store, "get_result", lambda s, r: results.get((s, r)))
    app = create_app()
    entry = app.state.router_registry.entry_for("dev-mini")
    native = routing._build_router_graph(entry.snapshot)

    class GraphAdapter:
        def __getattr__(self, name):
            return getattr(native, name)

        def scenario_path(self, *args):
            calls.append(args)
            return native.scenario_overlay_path(*args)

    class RiskService:
        def predict(self, **context):
            return RiskPredictionBatch(
                data_pack=context["data_pack"],
                graph_version=context["graph_version"],
                hazard_id=context["hazard_id"],
                impact_version=context["impact_version"],
                feature_schema_version="risk-features-v1",
                model_version="workspace-test-model",
                predicted_at=datetime.now(UTC),
                edge_risks=[
                    EdgeRiskPrediction(edge_id=str(e), probability=0.1)
                    for e in (101, 103, 105, 107, 109, 111)
                ],
            )

    entry.graph = GraphAdapter()
    app.state.risk_service = RiskService()
    with TestClient(app) as client:
        yield client, calls


def publish(client, overrides):
    resolved = client.post(
        "/api/v1/scenarios/resolve-edges",
        json={
            "data_pack": "dev-mini",
            "graph_version": "dev-mini-v1",
            "edge_ids": [e["edge_id"] for e in overrides],
        },
    )
    assert resolved.status_code == 200, resolved.text
    identity = resolved.json()
    created = client.post(
        "/api/v1/scenarios",
        json={
            "name": "Workspace integration",
            "data_pack": identity["data_pack"],
            "graph_version": identity["graph_version"],
            "network_release_id": identity["network_release_id"],
            "overrides": overrides,
        },
    )
    assert created.status_code == 201, created.text
    return created.json()["id"]


def test_api_workspace_block_read_result_reset_and_shared_native_isolation(scenario_client):
    client, calls = scenario_client
    request = {"data_pack": "dev-mini", "origin_node_id": "1", "destination_node_id": "6"}
    baseline = client.post("/api/v1/routes/compare", json=request)
    a = publish(client, [{"edge_id": "101", "blocked": True}])
    b = publish(client, [{"edge_id": "107", "blocked": True}])
    first = client.post("/api/v1/routes/compare", json={**request, "scenario_id": a})
    second = client.post("/api/v1/routes/compare", json={**request, "scenario_id": b})
    assert first.status_code == second.status_code == 200
    assert first.json()["shortest"]["edge_ids"] == ["107", "109", "111"]
    assert second.json() == baseline.json()
    assert client.post("/api/v1/routes/compare", json=request).json() == baseline.json()
    stored = client.get(f"/api/v1/scenarios/{a}/results/{first.headers['X-Scenario-Result-ID']}")
    assert stored.json()["response"] == first.json()
    assert client.get(f"/api/v1/scenarios/{a}").json()["id"] == a
    assert calls, "The real new native scenario boundary must be called"


def test_api_workspace_manual_risk_explicit_zero_and_unreachable(scenario_client):
    client, _ = scenario_client
    request = {
        "data_pack": "dev-mini",
        "origin_node_id": "1",
        "destination_node_id": "6",
        "risk_context": {
            "hazard_id": "test-hazard",
            "impact_version": "test-impact",
            "risk_lambda": 2,
        },
    }
    high = publish(client, [{"edge_id": "103", "risk_override": 1}])
    zero = publish(client, [{"edge_id": "103", "risk_override": 0}])
    high_route = client.post("/api/v1/routes/compare", json={**request, "scenario_id": high})
    zero_route = client.post("/api/v1/routes/compare", json={**request, "scenario_id": zero})
    assert high_route.status_code == zero_route.status_code == 200
    assert high_route.json()["safest"]["edge_ids"] == ["107", "109", "111"]
    assert zero_route.json()["safest"]["edge_ids"] == ["101", "103", "105"]
    no_exit = publish(
        client, [{"edge_id": "101", "blocked": True}, {"edge_id": "107", "blocked": True}]
    )
    result = client.post("/api/v1/routes/compare", json={**request, "scenario_id": no_exit})
    assert result.status_code == 404 and result.headers["X-Scenario-Result-ID"]

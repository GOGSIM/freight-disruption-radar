"""Real Scenario API/native integration; W11 fixture explicitly doubles storage/model."""

import copy
from dataclasses import replace

import pytest

from backend.tests.test_scenario_workspace_integration import (
    publish,
)
from backend.tests.test_scenario_workspace_integration import (
    scenario_client as scenario_client,
)
from ml.inference.service import EdgeRiskPrediction, RiskServiceUnavailable

pytest.importorskip("freight_router_py")

REQUEST = {
    "data_pack": "dev-mini",
    "origin_node_id": "1",
    "destination_node_id": "6",
    "risk_context": {"hazard_id": "test-hazard", "impact_version": "test-impact", "risk_lambda": 2},
}
PATH = "/api/v1/routes/compare-diagnostics"


@pytest.mark.parametrize("edge_id", [101, 103])
@pytest.mark.parametrize("source", ["file", "postgis"])
def test_reversed_stored_shapes_keep_directed_route_and_segment_geometry(
    scenario_client, monkeypatch, edge_id, source
):
    from backend.app import routing

    entry = scenario_client.app.state.router_registry.entry_for("dev-mini")
    original = scenario_client.post(PATH, json=REQUEST).json()["baseline"]
    if source == "file":
        entry.snapshot = replace(
            entry.snapshot,
            edges=tuple(
                edge.model_copy(update={"geometry": list(reversed(edge.geometry))})
                if edge.edge_id == edge_id
                else edge
                for edge in entry.snapshot.edges
            ),
        )
    else:
        edges = {edge.edge_id: edge for edge in entry.snapshot.edges}
        monkeypatch.setattr(routing, "_uses_postgis", lambda snapshot: True)
        monkeypatch.setattr(
            routing.db,
            "route_edge_geometries",
            lambda ids, *_: [
                {
                    "edge_id": str(i),
                    "geometry": {
                        "type": "LineString",
                        "coordinates": list(reversed(edges[i].geometry))
                        if i == edge_id
                        else edges[i].geometry,
                    },
                }
                for i in ids
            ],
        )
    response = scenario_client.post(PATH, json=REQUEST)
    assert response.status_code == 200, response.text
    assert response.json()["baseline"] == original
    # The shared builder keeps the previous route API coherent with diagnostics.
    comparison = scenario_client.post("/api/v1/routes/compare", json=REQUEST)
    assert comparison.status_code == 200, comparison.text
    assert comparison.json() == original["comparison"]


def test_real_api_one_batch_manual_provenance_persistence_and_baseline(
    scenario_client, monkeypatch
):
    client = scenario_client
    service = client.app.state.risk_service
    predict, captured = service.predict, []

    def count(**context):
        batch = predict(**context)
        captured.append((batch, copy.deepcopy(batch)))
        return batch

    monkeypatch.setattr(service, "predict", count)
    high = publish(client, [{"edge_id": "103", "risk_override": 1}])
    response = client.post(PATH, json={**REQUEST, "scenario_id": high})
    assert response.status_code == 200, response.text
    result = response.json()
    assert len(captured) == 1 and captured[0][0] == captured[0][1]
    assert result["baseline"]["comparison"]["safest"]["edge_ids"] == ["101", "103", "105"]
    assert result["scenario"]["comparison"]["safest"]["edge_ids"] == ["107", "109", "111"]
    segment = result["scenario"]["segments"]["shortest"][1]
    assert segment["source"] == "scenario" and segment["manual_risk"] == 1
    assert segment["model_risk"] == pytest.approx(0.1)
    assert len(result["context"]["batch_fingerprint"]) == 64
    assert result["context"]["explanation_status"] == "unavailable"
    assert result["context"]["registry_entry_id"] is None
    stored = client.get(
        f"/api/v1/scenarios/{high}/results/{response.headers['X-Scenario-Result-ID']}"
    )
    assert stored.json()["response"] == result
    assert len(captured) == 1, "Reading diagnostics never repeats inference"
    baseline = client.post(PATH, json=REQUEST).json()
    assert baseline["scenario"] is None
    assert baseline["baseline"] == result["baseline"]


def test_unreachable_keeps_independent_baseline_and_zero_trace(scenario_client):
    client = scenario_client
    blocked = publish(
        client, [{"edge_id": "101", "blocked": True}, {"edge_id": "107", "blocked": True}]
    )
    response = client.post(PATH, json={**REQUEST, "scenario_id": blocked})
    assert response.status_code == 200, response.text
    assert response.json()["scenario"] == {
        "status": "unreachable",
        "comparison": None,
        "segments": {"shortest": [], "safest": []},
    }
    assert response.json()["baseline"]["status"] == "ok"
    zero = client.post(PATH, json={**REQUEST, "destination_node_id": "1"}).json()
    assert zero["baseline"]["segments"] == {"shortest": [], "safest": []}
    assert zero["baseline"]["comparison"]["shortest"]["geometry"] is None


def test_api_explicit_zero_override_and_lambda_are_preserved(scenario_client):
    sid = publish(scenario_client, [{"edge_id": "103", "risk_override": 0}])
    request = copy.deepcopy(REQUEST)
    request["risk_context"]["risk_lambda"] = 0
    response = scenario_client.post(PATH, json={**request, "scenario_id": sid})
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["context"]["risk_lambda"] == 0
    assert (
        result["scenario"]["comparison"]["shortest"] == result["scenario"]["comparison"]["safest"]
    )
    segment = result["scenario"]["segments"]["safest"][1]
    assert segment["manual_risk"] == segment["effective_risk"] == 0
    assert segment["model_risk"] == pytest.approx(0.1) and segment["source"] == "scenario"


@pytest.mark.parametrize(
    "kind,status",
    [("duplicate", 422), ("unknown", 422), ("graph", 409), ("model", 409), ("unavailable", 503)],
)
def test_bad_batch_never_reaches_native_or_success(scenario_client, monkeypatch, kind, status):
    client = scenario_client
    service = client.app.state.risk_service
    predict = service.predict

    def bad(**context):
        if kind == "unavailable":
            raise RiskServiceUnavailable("not ready")
        batch = predict(**context)
        if kind == "duplicate":
            batch.edge_risks.append(batch.edge_risks[0])
        if kind == "unknown":
            batch.edge_risks.append(EdgeRiskPrediction(edge_id="99999999", probability=0.2))
        if kind == "graph":
            batch.graph_version = "wrong"
        if kind == "model":
            batch.model_version = "wrong"
        return batch

    monkeypatch.setattr(service, "predict", bad)
    request = copy.deepcopy(REQUEST)
    request["destination_node_id"] = "1"
    request["risk_context"]["model_version"] = "workspace-test-model"
    response = client.post(PATH, json=request)
    assert response.status_code == status, response.text


def test_eu_guard_and_base_diagnostics(scenario_client):
    client = scenario_client
    request = {k: v for k, v in REQUEST.items() if k != "risk_context"}
    result = client.post(PATH, json=request)
    assert result.status_code == 200, result.text
    assert result.json()["baseline"]["comparison"]["safest"]["status"] == "unavailable"
    assert all(s["source"] == "base" for s in result.json()["baseline"]["segments"]["shortest"])
    assert client.post(PATH, json={**REQUEST, "data_pack": "eu-nl-de-be-2024"}).status_code == 503


@pytest.mark.parametrize("value", [True, False, "0", "2", None])
def test_diagnostics_rejects_lambda_coercion_before_inference(scenario_client, value):
    request = copy.deepcopy(REQUEST)
    request["risk_context"]["risk_lambda"] = value
    assert scenario_client.post(PATH, json=request).status_code == 422

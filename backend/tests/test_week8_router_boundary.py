"""Participant 2's stable routing boundary, without changing participant 3's API.

The endpoint remains the existing Week 7 API. PR #22 deliberately changes the
HTTP mapping of native ``unreachable`` from 422 to 404; the test selects that
single documented mapping from the owning adapter's RouteNotFound exception.
No test accepts an arbitrary error code or relies on a DB/model artifact.
"""
from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from backend.app import routing
from backend.app.main import create_app
from ml.inference.service import RiskPredictionBatch

PATH = "/api/v1/routes/compare"
REQUEST = {"data_pack": "dev-mini", "origin_node_id": "1", "destination_node_id": "6"}


@pytest.fixture
def client():
    # Force the file/native boundary even when a developer has a configured DB.
    with (
        patch("backend.app.db.psycopg_database_url", return_value=None),
        patch("backend.app.routing._uses_postgis", return_value=False),
    ):
        app = create_app()
        app.state.router_registry = routing.RouterRegistry.from_data_packs(preload_graphs=False)
        app.state.risk_service = None
        with TestClient(app) as test_client:
            yield test_client


@pytest.mark.parametrize("endpoint", ["origin", "destination"])
@pytest.mark.parametrize("node_id", [
    "01", "+1", "-0", "1.0", "", "9223372036854775808", "-9223372036854775809",
])
def test_noncanonical_or_overflow_ids_are_422_before_native_search(client, endpoint, node_id):
    with patch.object(client.app.state.router_registry, "shortest_path") as search:
        response = client.post(PATH, json={**REQUEST, f"{endpoint}_node_id": node_id})
    assert response.status_code == 422, response.text
    search.assert_not_called()


@pytest.mark.parametrize("endpoint", ["origin", "destination"])
@pytest.mark.parametrize("coordinate", [
    {"lat": 91, "lon": 0}, {"lat": 0, "lon": 181},
    {"lat": -91, "lon": 0}, {"lat": 0, "lon": -181},
])
def test_invalid_coordinates_are_422_before_native_search(client, endpoint, coordinate):
    request = {**REQUEST, endpoint: coordinate}
    del request[f"{endpoint}_node_id"]
    with patch.object(client.app.state.router_registry, "shortest_path") as search:
        response = client.post(PATH, json=request)
    assert response.status_code == 422, response.text
    search.assert_not_called()


@pytest.mark.parametrize("endpoint", ["origin", "destination"])
def test_missing_and_ambiguous_endpoint_modes_are_422(client, endpoint):
    missing = dict(REQUEST)
    del missing[f"{endpoint}_node_id"]
    for request in (missing, {**REQUEST, endpoint: {"lat": 29.75, "lon": -95.4}}):
        assert client.post(PATH, json=request).status_code == 422


def test_unknown_pack_is_404_and_unknown_node_is_422(client):
    assert client.post(PATH, json={**REQUEST, "data_pack": "not-loaded"}).status_code == 404
    with patch.object(client.app.state.router_registry, "shortest_path") as search:
        response = client.post(PATH, json={**REQUEST, "origin_node_id": "999999999"})
    assert response.status_code == 422, response.text
    search.assert_not_called()


def test_unavailable_native_module_is_503_not_a_fixture_route(client):
    with patch("backend.app.routing._build_router_graph",
               side_effect=routing.RouterBindingUnavailable("native unavailable")):
        response = client.post(PATH, json=REQUEST)
    assert response.status_code == 503, response.text
    assert "shortest" not in response.json()


def test_missing_risk_service_is_503_not_a_base_risk_safe_route(client):
    response = client.post(PATH, json={**REQUEST, "risk_context": {
        "hazard_id": "test-event", "impact_version": "test-v1", "risk_lambda": 2,
    }})
    assert response.status_code == 503, response.text
    assert "safest" not in response.json()


def test_unreachable_uses_the_owning_adapter_http_mapping(client):
    failed = {"status": "unreachable", "nodes": [], "edges": [], "distance_m": None,
              "weighted_risk": None, "max_edge_risk": None, "expanded_nodes": 1}
    with patch.object(client.app.state.router_registry, "shortest_path", return_value=failed):
        response = client.post(PATH, json=REQUEST)
    expected_status = 404 if hasattr(routing, "RouteNotFound") else 422
    assert response.status_code == expected_status, response.text
    assert "unreachable" in response.text.lower()
    assert "shortest" not in response.json()


@pytest.mark.parametrize("with_risk_context", [False, True])
def test_same_node_preserves_null_geometry_and_zero_metrics(client, with_risk_context):
    zero = {"status": "ok", "nodes": [1], "edges": [], "distance_m": 0.0,
            "weighted_risk": 0.0, "max_edge_risk": 0.0, "expanded_nodes": 1}
    request = {**REQUEST, "destination_node_id": "1"}
    if with_risk_context:
        request["risk_context"] = {"hazard_id": "test-event", "impact_version": "test-v1"}

        class EmptyRiskService:
            def predict(self, **context):
                return RiskPredictionBatch(**{key: context[key] for key in (
                    "data_pack", "hazard_id", "graph_version", "impact_version",
                )}, feature_schema_version="risk-features-v1", model_version="test-model",
                    predicted_at=datetime(2026, 10, 25, tzinfo=UTC), edge_risks=[])

        client.app.state.risk_service = EmptyRiskService()
    with (
        patch.object(client.app.state.router_registry, "shortest_path", return_value=zero),
        patch.object(client.app.state.router_registry, "compare_with_risk",
                     return_value=(zero, zero)),
    ):
        response = client.post(PATH, json=request)
    assert response.status_code == 200, response.text
    result = response.json()
    for name in ("shortest", "safest") if with_risk_context else ("shortest",):
        assert result[name] == {"status": "ok", "edge_ids": [], "distance_m": 0.0,
                                "weighted_risk": 0.0, "max_edge_risk": 0.0,
                                "geometry": None, "reason": None}
    if not with_risk_context:
        assert result["safest"]["status"] == "unavailable"
        assert result["safest"]["geometry"] is None


def test_native_algorithms_keep_explicit_failure_shapes_and_graph_reuse():
    native = pytest.importorskip("freight_router_py", reason="requires built native router")
    graph = native.RouterGraph("week8", "week8-v1", 1,
        [0, -1, 2], [0.0, 0.0, 0.0], [0.0, 0.1, 0.2],
        [-10], [0], [-1], [10.0], [0.25])
    for search in (graph.shortest_path, graph.astar_path,
                   lambda source, target: graph.shortest_path_with_risk(source, target, [], []),
                   lambda source, target: graph.risk_aware_path(source, target, [], [], 2.0)):
        baseline = search(0, -1)
        for source, target, status in (
            (999, -1, "invalid_source"), (0, 999, "invalid_target"), (0, 2, "unreachable"),
        ):
            result = search(source, target)
            assert result["status"] == status
            assert result["nodes"] == result["edges"] == []
            assert all(result[key] is None for key in (
                "distance_m", "weighted_risk", "max_edge_risk",
            ))
            assert search(0, -1) == baseline
        same = search(0, 0)
        assert same["status"] == "ok" and same["nodes"] == [0] and same["edges"] == []
        assert all(same[key] == 0.0 for key in ("distance_m", "weighted_risk", "max_edge_risk"))

from __future__ import annotations

from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.app.main import create_app
from ml.inference.service import RiskContextMismatch, UnavailableRiskService


def assert_envelope(response, status_code, code):
    assert response.status_code == status_code, response.text
    assert set(response.json()) == {"error"}
    error = response.json()["error"]
    assert error["code"] == code
    assert isinstance(error["message"], str) and error["message"]
    assert isinstance(error["details"], dict)
    assert error["request_id"] == response.headers["X-Request-ID"]


def test_request_id_is_returned_in_body_and_header():
    with patch("backend.app.db.psycopg_database_url", return_value=None):
        with TestClient(create_app()) as client:
            response = client.get("/missing", headers={"X-Request-ID": "week8-test"})
    assert_envelope(response, 404, "not_found")
    assert response.headers["X-Request-ID"] == "week8-test"


def test_unknown_pack_and_unreachable_route_are_404():
    with patch("backend.app.db.psycopg_database_url", return_value=None):
        with TestClient(create_app()) as client:
            unknown = client.post(
                "/api/v1/routes/compare",
                json={
                    "data_pack": "missing",
                    "origin_node_id": "1",
                    "destination_node_id": "6",
                },
            )
            entry = client.app.state.router_registry.entry_for("dev-mini")

            class Unreachable:
                def shortest_path(self, _source, _target):
                    return {"status": "unreachable", "nodes": [], "edges": [], "distance_m": None}

            entry.graph = Unreachable()
            unreachable = client.post(
                "/api/v1/routes/compare",
                json={
                    "data_pack": "dev-mini",
                    "origin_node_id": "1",
                    "destination_node_id": "6",
                },
            )
    assert_envelope(unknown, 404, "not_found")
    assert_envelope(unreachable, 404, "not_found")


def test_extra_fields_bad_endpoints_and_lambda_are_422():
    with patch("backend.app.db.psycopg_database_url", return_value=None):
        with TestClient(create_app()) as client:
            responses = [
                client.post(
                    "/api/v1/routes/compare",
                    json={
                        "data_pack": "dev-mini",
                        "origin_node_id": "1",
                        "destination_node_id": "6",
                        "risk_lambda": 2,
                    },
                ),
                client.post(
                    "/api/v1/routes/compare",
                    json={
                        "data_pack": "dev-mini",
                        "origin_node_id": "bad",
                        "destination_node_id": "6",
                    },
                ),
                client.post(
                    "/api/v1/routes/compare",
                    json={
                        "data_pack": "dev-mini",
                        "origin_node_id": "1",
                        "destination_node_id": "6",
                        "risk_context": {
                            "hazard_id": "dev-mini:noaa:test",
                            "impact_version": "intersects-v1",
                            "risk_lambda": -1,
                        },
                    },
                ),
            ]
    for response in responses:
        assert_envelope(response, 422, "invalid_request")


def test_version_conflict_and_unavailable_service_are_mapped():
    class ConflictService:
        def predict(self, **_kwargs):
            raise RiskContextMismatch("version mismatch")

    with patch("backend.app.db.psycopg_database_url", return_value=None):
        with TestClient(create_app()) as client:
            payload = {
                "data_pack": "dev-mini",
                "hazard_id": "dev-mini:noaa:test",
                "impact_version": "intersects-v1",
            }
            client.app.state.risk_service = ConflictService()
            conflict = client.post("/api/v1/risk/predict", json=payload)
            client.app.state.risk_service = UnavailableRiskService("artifact unavailable")
            unavailable = client.post("/api/v1/risk/predict", json=payload)
    assert_envelope(conflict, 409, "context_conflict")
    assert_envelope(unavailable, 503, "service_unavailable")


def test_configured_database_failure_never_falls_back_to_fixture():
    with (
        patch("backend.app.db.is_configured", return_value=True),
        patch("backend.app.db.list_data_packs", side_effect=RuntimeError("secret database detail")),
    ):
        with TestClient(create_app()) as client:
            response = client.get("/api/v1/data-packs")
    assert_envelope(response, 503, "service_unavailable")
    assert "secret database detail" not in response.text


def test_unexpected_error_is_sanitized_500():
    class BrokenService:
        def predict(self, **_kwargs):
            raise RuntimeError("private stack detail")

    with patch("backend.app.db.psycopg_database_url", return_value=None):
        app = create_app()
        app.state.risk_service = BrokenService()
        with TestClient(app, raise_server_exceptions=False) as client:
            response = client.post(
                "/api/v1/risk/predict",
                json={
                    "data_pack": "dev-mini",
                    "hazard_id": "dev-mini:noaa:test",
                    "impact_version": "intersects-v1",
                },
            )
    assert_envelope(response, 500, "internal_error")
    assert response.json()["error"]["message"] == "Internal server error"
    assert "private stack detail" not in response.text

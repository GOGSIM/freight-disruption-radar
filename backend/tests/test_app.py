from __future__ import annotations

import os
import unittest
from dataclasses import replace
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import patch

from backend.app import settings
from ml.inference.service import (
    EdgeRiskPrediction,
    RiskEntityNotFound,
    RiskFeaturesUnavailable,
    RiskPredictionBatch,
    UnavailableRiskService,
)

try:
    from fastapi.testclient import TestClient
except (ModuleNotFoundError, RuntimeError):  # pragma: no cover - depends on backend extra
    TestClient = None


@unittest.skipIf(TestClient is None, "FastAPI TestClient requires backend extras")
class AppTests(unittest.TestCase):
    def setUp(self) -> None:
        from backend.app.main import create_app

        database_url = patch("backend.app.db.psycopg_database_url", return_value=None)
        database_url.start()
        self.addCleanup(database_url.stop)
        self.client = TestClient(create_app())

    def test_demo_state_preserves_unknown_severity_on_get_and_put(self) -> None:
        from backend.app.fixtures import load_example
        payload = load_example("demo-state.json")
        payload["hazards"][0]["severity"] = None
        with patch("backend.app.db.is_configured", return_value=True), patch(
            "backend.app.db.demo_state", return_value=payload
        ):
            response = self.client.get("/api/v1/demo-state")
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.json()["hazards"][0]["severity"])
        with patch.dict(os.environ, {"ADMIN_TOKEN": "test-only"}), patch(
            "backend.app.db.is_configured", return_value=True
        ), patch("backend.app.db.replace_demo_state", return_value={
            "data_pack_count": len(payload["data_packs"]),
            "hazard_count": len(payload["hazards"]),
        }) as write:
            response = self.client.put("/api/v1/demo-state", json=payload,
                                       headers={"X-Admin-Token": "test-only"})
            self.assertEqual(response.status_code, 200)
            self.assertIsNone(write.call_args.args[0]["hazards"][0]["severity"])
            for invalid in (-0.1, 1.1):
                payload["hazards"][0]["severity"] = invalid
                self.assertEqual(self.client.put("/api/v1/demo-state", json=payload,
                    headers={"X-Admin-Token": "test-only"}).status_code, 422)
            del payload["hazards"][0]["severity"]
            self.assertEqual(self.client.put("/api/v1/demo-state", json=payload,
                headers={"X-Admin-Token": "test-only"}).status_code, 422)
            self.assertEqual(write.call_count, 1)

    def test_health_live(self) -> None:
        response = self.client.get("/health/live")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})

    def test_health_ready_requires_database(self) -> None:
        with patch.dict(settings._DOTENV, {}, clear=True), patch.dict(os.environ, {}, clear=True):
            response = self.client.get("/health/ready")

        self.assertEqual(response.status_code, 503)
        self.assertEqual(
            response.json()["error"]["details"]["checks"]["database"]["configured"],
            False,
        )
        self.assertEqual(response.headers["X-Request-ID"], response.json()["error"]["request_id"])

    def test_openapi_contains_week_1_routes(self) -> None:
        openapi = self.client.get("/openapi.json").json()
        paths = openapi["paths"]

        expected_paths = {
            "/health/live",
            "/health/ready",
            "/api/v1/data-packs",
            "/api/v1/regions",
            "/api/v1/freight/summary",
            "/api/v1/hazards",
            "/api/v1/hazards/{hazard_id}",
            "/api/v1/hazards/{hazard_id}/exposure",
            "/api/v1/routes/compare",
            "/api/v1/roads",
            "/api/v1/risk/prediction",
            "/api/v1/risk/predict",
        }

        self.assertTrue(expected_paths.issubset(paths))

    def test_database_catalog_includes_registered_houston_graph(self) -> None:
        rows = [
            {"id": "dev-mini", "name": "DB Mini", "status": "ready",
             "graph_version": "old-version"},
            {"id": "us-gulf", "name": "US Gulf", "status": "planned",
             "graph_version": None},
        ]
        with patch("backend.app.db.is_configured", return_value=True), patch(
            "backend.app.db.list_data_packs", return_value=rows
        ):
            response = self.client.get("/api/v1/data-packs")
        self.assertEqual(response.status_code, 200)
        catalog = {row["id"]: row for row in response.json()}
        self.assertEqual(catalog["dev-mini"]["name"], "DB Mini")
        self.assertEqual(catalog["us-gulf"]["status"], "planned")
        for pack in ("dev-mini", "osm-houston-downtown"):
            roads = self.client.get("/api/v1/roads", params={"data_pack": pack})
            self.assertEqual(roads.status_code, 200)
            self.assertEqual(catalog[pack]["status"], "ready")
            self.assertEqual(catalog[pack]["graph_version"], roads.json()["graph_version"])

    def test_catalog_does_not_advertise_unregistered_graph_as_ready(self) -> None:
        from backend.app.routing import RouterRegistry

        self.client.app.state.router_registry = RouterRegistry({})
        rows = [{"id": "custom-pack", "name": "Custom", "status": "ready",
                 "graph_version": "custom-v1"}]
        with patch("backend.app.db.list_data_packs", return_value=rows):
            response = self.client.get("/api/v1/data-packs")
        self.assertEqual(response.status_code, 200)
        for row in response.json():
            self.assertEqual(row["status"], "planned")
            self.assertIsNone(row["graph_version"])

    def test_data_pack_catalog_marks_freight_only_pack_as_planned(self) -> None:
        response = self.client.get("/api/v1/data-packs")
        self.assertEqual(response.status_code, 200)
        rows = {row["id"]: row for row in response.json()}
        self.assertEqual(rows["dev-mini"]["status"], "ready")
        self.assertEqual(rows["eurostat-cross-trade-v0"], {
            "id": "eurostat-cross-trade-v0",
            "name": "Eurostat Cross-trade v0",
            "status": "planned",
            "graph_version": None,
        })
        self.assertEqual(self.client.get(
            "/api/v1/roads?data_pack=eurostat-cross-trade-v0"
        ).status_code, 404)

    def test_hazards_support_week_5_filters(self) -> None:
        response = self.client.get(
            "/api/v1/hazards",
            params={
                "type": "flood",
                "bbox": "-95.39,29.74,-95.35,29.76",
                "time_from": "2026-09-15T00:00:00Z",
                "time_to": "2026-09-16T23:59:59Z",
            },
        )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(len(payload), 1)
        self.assertEqual(payload[0]["id"], "dev-mini:noaa:NWS-2026-09-15-HOU-FLOOD")

    def test_hazard_detail_uses_week_5_source_metadata(self) -> None:
        response = self.client.get("/api/v1/hazards/dev-mini:fema:DR-4700-TX")

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["source"], "fema")
        self.assertEqual(payload["geometry_method"], "designated-area-centroid")
        self.assertEqual(payload["confidence"], 0.55)

    def test_route_compare_uses_week_4_local_graph_adapter(self) -> None:
        class FakeRouterGraph:
            def __init__(self, *args):
                self.data_pack_id, self.graph_version, self.network_release_id = args[:3]

            def shortest_path(self, source: int, target: int) -> dict[str, object]:
                return {
                    "status": "ok",
                    "nodes": [source, 2, 3, target],
                    "edges": [101, 103, 105],
                    "distance_m": 3000.0,
                }

        router = SimpleNamespace(
            RouterGraph=FakeRouterGraph,
        )
        with patch("importlib.import_module", return_value=router):
            response = self.client.post(
                "/api/v1/routes/compare",
                json={"data_pack": "dev-mini", "origin_node_id": "1", "destination_node_id": "6"},
            )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["graph_version"], "dev-mini-v1")
        self.assertEqual(payload["shortest"]["edge_ids"], ["101", "103", "105"])
        self.assertEqual(payload["shortest"]["distance_m"], 3000.0)
        self.assertEqual(payload["safest"]["status"], "unavailable")

    def test_route_compare_serializes_signed_int64_edge_ids(self) -> None:
        entry = self.client.app.state.router_registry.entry_for("dev-mini")
        negative_edge = entry.snapshot.edges[0].model_copy(update={"edge_id": -1})
        entry.snapshot = replace(
            entry.snapshot,
            edges=(negative_edge, *entry.snapshot.edges[1:]),
        )

        class FakeRouterGraph:
            def shortest_path(self, source: int, target: int) -> dict[str, object]:
                return {
                    "status": "ok",
                    "nodes": [source, target],
                    "edges": [-1],
                    "distance_m": negative_edge.distance_m,
                }

        entry.graph = FakeRouterGraph()
        response = self.client.post(
            "/api/v1/routes/compare",
            json={"data_pack": "dev-mini", "origin_node_id": "1", "destination_node_id": "2"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["shortest"]["edge_ids"], ["-1"])

    def test_route_compare_same_node_has_null_geometry(self) -> None:
        class FakeRouterGraph:
            def __init__(self, *args):
                self.data_pack_id, self.graph_version, self.network_release_id = args[:3]

            def shortest_path(self, source: int, target: int) -> dict[str, object]:
                return {
                    "status": "ok",
                    "nodes": [source],
                    "edges": [],
                    "distance_m": 0.0,
                }

        with patch(
            "importlib.import_module",
            return_value=SimpleNamespace(RouterGraph=FakeRouterGraph),
        ):
            response = self.client.post(
                "/api/v1/routes/compare",
                json={"data_pack": "dev-mini", "origin_node_id": "1", "destination_node_id": "1"},
            )

        self.assertEqual(response.status_code, 200)
        payload = response.json()["shortest"]
        self.assertEqual(payload["edge_ids"], [])
        self.assertEqual(payload["distance_m"], 0.0)
        self.assertIsNone(payload["geometry"])

    def test_batch_risk_prediction_uses_loaded_service_and_string_edge_ids(self) -> None:
        class FakeRiskService:
            def predict(self, **kwargs: object) -> RiskPredictionBatch:
                return RiskPredictionBatch(
                    hazard_id=str(kwargs["hazard_id"]),
                    data_pack=str(kwargs["data_pack"]),
                    graph_version=str(kwargs["graph_version"]),
                    impact_version=str(kwargs["impact_version"]),
                    feature_schema_version="risk-features-v1",
                    model_version="logistic-regression-test-v1",
                    predicted_at=datetime(2026, 10, 13, tzinfo=UTC),
                    edge_risks=[EdgeRiskPrediction(edge_id="103", probability=0.8125)],
                )

        self.client.app.state.risk_service = FakeRiskService()
        response = self.client.post(
            "/api/v1/risk/predict",
            json={
                "data_pack": "dev-mini",
                "hazard_id": "dev-mini:noaa:test",
                "impact_version": "intersects-v1",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["edge_risks"], [{"edge_id": "103", "probability": 0.8125}])

    def test_batch_risk_prediction_rejects_client_supplied_features(self) -> None:
        response = self.client.post(
            "/api/v1/risk/predict",
            json={
                "data_pack": "dev-mini",
                "hazard_id": "dev-mini:noaa:test",
                "impact_version": "intersects-v1",
                "features": {"hazard_severity": 1.0},
            },
        )

        self.assertEqual(response.status_code, 422)

    def test_batch_risk_prediction_without_artifact_is_explicit_503(self) -> None:
        self.client.app.state.risk_service = UnavailableRiskService("artifact not configured")

        response = self.client.post(
            "/api/v1/risk/predict",
            json={
                "data_pack": "dev-mini",
                "hazard_id": "dev-mini:noaa:test",
                "impact_version": "intersects-v1",
            },
        )

        self.assertEqual(response.status_code, 503)
        self.assertIn("artifact not configured", response.json()["error"]["message"])

    def test_batch_risk_prediction_returns_404_for_unknown_hazard(self) -> None:
        class UnknownHazardService:
            def predict(self, **_kwargs: object) -> RiskPredictionBatch:
                raise RiskEntityNotFound("unknown hazard: dev-mini:noaa:unknown")

        self.client.app.state.risk_service = UnknownHazardService()
        response = self.client.post(
            "/api/v1/risk/predict",
            json={
                "data_pack": "dev-mini",
                "hazard_id": "dev-mini:noaa:unknown",
                "impact_version": "intersects-v1",
            },
        )

        self.assertEqual(response.status_code, 404)
        self.assertIn("unknown hazard", response.json()["error"]["message"])

    def test_batch_risk_prediction_returns_503_when_features_are_not_ready(self) -> None:
        class PendingFeaturesService:
            def predict(self, **_kwargs: object) -> RiskPredictionBatch:
                raise RiskFeaturesUnavailable("feature calculation has not started")

        self.client.app.state.risk_service = PendingFeaturesService()
        response = self.client.post(
            "/api/v1/risk/predict",
            json={
                "data_pack": "dev-mini",
                "hazard_id": "dev-mini:fema:DR-4700-TX",
                "impact_version": "intersects-v1",
            },
        )

        self.assertEqual(response.status_code, 503)
        self.assertIn("has not started", response.json()["error"]["message"])

    def test_batch_risk_prediction_allows_completed_empty_result(self) -> None:
        class EmptyReadyService:
            def predict(self, **kwargs: object) -> RiskPredictionBatch:
                return RiskPredictionBatch(
                    hazard_id=str(kwargs["hazard_id"]),
                    data_pack=str(kwargs["data_pack"]),
                    graph_version=str(kwargs["graph_version"]),
                    impact_version=str(kwargs["impact_version"]),
                    feature_schema_version="risk-features-v1",
                    model_version="logistic-regression-test-v1",
                    predicted_at=datetime(2026, 10, 13, tzinfo=UTC),
                    edge_risks=[],
                )

        self.client.app.state.risk_service = EmptyReadyService()
        response = self.client.post(
            "/api/v1/risk/predict",
            json={
                "data_pack": "dev-mini",
                "hazard_id": "dev-mini:gdacs:TC-2026-0001",
                "impact_version": "intersects-v1",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["edge_risks"], [])

    def test_unknown_route_data_pack_returns_404_without_fixture_fallback(self) -> None:
        response = self.client.post(
            "/api/v1/routes/compare",
            json={
                "data_pack": "typo-pack",
                "origin_node_id": "1",
                "destination_node_id": "6",
            },
        )
        self.assertEqual(response.status_code, 404)

    def test_roads_endpoint_returns_string_ids_and_edge_geometry(self) -> None:
        response = self.client.get("/api/v1/roads", params={"data_pack": "dev-mini"})
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["graph_version"], "dev-mini-v1")
        self.assertEqual(payload["features"][0]["properties"]["edge_id"], "101")
        self.assertEqual(payload["features"][0]["geometry"]["type"], "LineString")


if __name__ == "__main__":
    unittest.main()

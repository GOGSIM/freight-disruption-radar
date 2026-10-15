from __future__ import annotations

import os
import unittest
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import patch

from backend.app import settings

try:
    from fastapi.testclient import TestClient
except (ModuleNotFoundError, RuntimeError):  # pragma: no cover - depends on backend extra
    TestClient = None


@unittest.skipIf(TestClient is None, "FastAPI TestClient requires backend extras")
class AppTests(unittest.TestCase):
    def setUp(self) -> None:
        from backend.app.main import create_app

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
        self.assertEqual(response.json()["detail"]["configured"], False)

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
        }

        self.assertTrue(expected_paths.issubset(paths))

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
                pass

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
                pass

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

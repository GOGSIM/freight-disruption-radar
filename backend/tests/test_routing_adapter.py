from __future__ import annotations

import unittest
from dataclasses import replace
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import patch

from backend.app.routing import DATA_PACKS, RouterRegistry, compare_shortest_route
from backend.app.schemas import RouteCompareRequest
from ml.inference.service import EdgeRiskPrediction, RiskPredictionBatch


def fake_router_module(status: str = "ok"):
    class FakeRouterGraph:
        constructions = 0

        def __init__(self, *args):
            FakeRouterGraph.constructions += 1
            fake_router_module.last_args = args
            self.data_pack_id, self.graph_version, self.network_release_id = args[:3]

        def shortest_path(self, source: int, target: int):
            fake_router_module.last_route_args = (source, target)
            if status != "ok":
                return {"status": status, "nodes": [], "edges": [], "distance_m": None}
            if source == target:
                return {"status": "ok", "nodes": [source], "edges": [], "distance_m": 0.0}
            return {
                "status": "ok",
                "nodes": [source, 2, 3, target],
                "edges": [101, 103, 105],
                "distance_m": 3000.0,
            }

        def shortest_path_with_risk(
            self,
            source: int,
            target: int,
            edge_ids: list[int],
            probabilities: list[float],
        ):
            fake_router_module.last_overlay = (edge_ids, probabilities)
            return {
                "status": "ok",
                "nodes": [source, 2, 3, target],
                "edges": [101, 103, 105],
                "distance_m": 3000.0,
                "weighted_risk": 0.1234567,
                "max_edge_risk": 0.7654321,
            }

        def risk_aware_path(
            self,
            source: int,
            target: int,
            edge_ids: list[int],
            probabilities: list[float],
            risk_lambda: float,
        ):
            fake_router_module.last_risk_lambda = risk_lambda
            edges = [101, 103, 105] if risk_lambda == 0.0 else [107, 109, 111]
            return {
                "status": "ok",
                "nodes": [source, 4, 5, target],
                "edges": edges,
                "distance_m": 3600.0 if risk_lambda else 3000.0,
                "weighted_risk": 0.1 if risk_lambda else 0.55,
                "max_edge_risk": 0.2 if risk_lambda else 0.9,
            }

    return SimpleNamespace(RouterGraph=FakeRouterGraph)


def fake_registry(router: SimpleNamespace) -> RouterRegistry:
    with patch("importlib.import_module", return_value=router):
        return RouterRegistry.from_data_packs({"dev-mini": DATA_PACKS["dev-mini"]})


class RoutingAdapterTests(unittest.TestCase):
    @staticmethod
    def risk_service():
        class FakeRiskService:
            def predict(self, **kwargs: object) -> RiskPredictionBatch:
                return RiskPredictionBatch(
                    hazard_id=str(kwargs["hazard_id"]),
                    data_pack=str(kwargs["data_pack"]),
                    graph_version=str(kwargs["graph_version"]),
                    impact_version=str(kwargs["impact_version"]),
                    feature_schema_version="risk-features-v1",
                    model_version="model-test-v1",
                    predicted_at=datetime(2026, 10, 13, tzinfo=UTC),
                    edge_risks=[
                        EdgeRiskPrediction(edge_id="103", probability=0.9),
                        EdgeRiskPrediction(edge_id="109", probability=0.1),
                    ],
                )

        return FakeRiskService()

    def test_dev_mini_shortest_route_uses_cpp_binding(self) -> None:
        router = fake_router_module()
        registry = fake_registry(router)

        response = compare_shortest_route(
            RouteCompareRequest(data_pack="dev-mini", origin_node_id="1", destination_node_id="6"),
            registry=registry,
        )

        self.assertEqual(response.graph_version, "dev-mini-v1")
        self.assertEqual(response.shortest.edge_ids, ["101", "103", "105"])
        self.assertEqual(response.shortest.distance_m, 3000.0)
        self.assertEqual(response.safest.status, "unavailable")
        self.assertEqual(fake_router_module.last_args[0], "dev-mini")
        self.assertEqual(fake_router_module.last_args[1], "dev-mini-v1")
        self.assertEqual(fake_router_module.last_args[2], 1)
        self.assertEqual(fake_router_module.last_route_args, (1, 6))
        self.assertEqual(
            response.shortest.geometry.model_dump(mode="json"),
            {
                "type": "LineString",
                "coordinates": [
                    [-95.4, 29.75],
                    [-95.38, 29.75],
                    [-95.36, 29.75],
                    [-95.34, 29.75],
                ],
            },
        )

    def test_router_graph_is_cached_in_registry(self) -> None:
        router = fake_router_module()
        registry = fake_registry(router)

        compare_shortest_route(
            RouteCompareRequest(data_pack="dev-mini", origin_node_id="1", destination_node_id="6"),
            registry=registry,
        )
        compare_shortest_route(
            RouteCompareRequest(data_pack="dev-mini", origin_node_id="1", destination_node_id="6"),
            registry=registry,
        )

        self.assertEqual(router.RouterGraph.constructions, 1)

    def test_coordinates_resolve_to_nearest_road_nodes(self) -> None:
        router = fake_router_module()
        registry = fake_registry(router)
        from backend.app.endpoint_policy import EndpointPolicy

        registry.endpoint_policies = {"dev-mini": EndpointPolicy(
            data_pack="dev-mini", graph_version="dev-mini-v1", network_release_id="1",
            version="test-snap-v1", bbox=(-95.41,29.74,-95.33,29.78), max_snap_distance_m=100,
        )}

        response = compare_shortest_route(
            RouteCompareRequest(
                data_pack="dev-mini",
                origin={"lat": 29.7501, "lon": -95.4001},
                destination={"lat": 29.7501, "lon": -95.3399},
            ),
            registry=registry,
        )

        self.assertEqual(response.shortest.edge_ids, ["101", "103", "105"])
        self.assertEqual(fake_router_module.last_route_args, (1, 6))

    def test_unreachable_route_is_reported_from_cpp_status(self) -> None:
        router = fake_router_module(status="unreachable")
        registry = fake_registry(router)
        with self.assertRaisesRegex(ValueError, "unreachable"):
            compare_shortest_route(
                RouteCompareRequest(
                    data_pack="dev-mini", origin_node_id="1", destination_node_id="6"
                ),
                registry=registry,
            )

    def test_zero_length_route_has_null_geometry(self) -> None:
        router = fake_router_module()
        registry = fake_registry(router)

        response = compare_shortest_route(
            RouteCompareRequest(data_pack="dev-mini", origin_node_id="1", destination_node_id="1"),
            registry=registry,
        )

        self.assertEqual(response.shortest.edge_ids, [])
        self.assertEqual(response.shortest.distance_m, 0.0)
        self.assertIsNone(response.shortest.geometry)

    def test_risk_metrics_use_the_same_six_decimal_precision(self) -> None:
        router = fake_router_module()
        registry = fake_registry(router)
        entry = registry.entry_for("dev-mini")
        entry.snapshot = replace(
            entry.snapshot,
            edges=tuple(
                edge.model_copy(update={"fixture_risk": 0.1234567})
                if edge.edge_id in {101, 103, 105}
                else edge
                for edge in entry.snapshot.edges
            ),
        )

        response = compare_shortest_route(
            RouteCompareRequest(data_pack="dev-mini", origin_node_id="1", destination_node_id="6"),
            registry=registry,
        )

        self.assertEqual(response.shortest.weighted_risk, 0.123457)
        self.assertEqual(response.shortest.max_edge_risk, 0.123457)

    def test_risk_context_passes_request_scoped_overlay_to_native_boundary(self) -> None:
        router = fake_router_module()
        registry = fake_registry(router)

        response = compare_shortest_route(
            RouteCompareRequest(
                data_pack="dev-mini",
                origin_node_id="1",
                destination_node_id="6",
                risk_context={
                    "hazard_id": "dev-mini:noaa:test",
                    "impact_version": "intersects-v1",
                    "risk_lambda": 2.0,
                },
            ),
            registry=registry,
            risk_service=self.risk_service(),
        )

        self.assertEqual(response.shortest.edge_ids, ["101", "103", "105"])
        self.assertEqual(response.safest.edge_ids, ["107", "109", "111"])
        self.assertEqual(response.risk_version, "model-test-v1")
        self.assertEqual(response.shortest.weighted_risk, 0.123457)
        self.assertEqual(response.shortest.max_edge_risk, 0.765432)
        self.assertEqual(fake_router_module.last_overlay, ([103, 109], [0.9, 0.1]))
        self.assertEqual(fake_router_module.last_risk_lambda, 2.0)

    def test_risk_lambda_zero_returns_same_native_route(self) -> None:
        router = fake_router_module()
        registry = fake_registry(router)

        response = compare_shortest_route(
            RouteCompareRequest(
                data_pack="dev-mini",
                origin_node_id="1",
                destination_node_id="6",
                risk_context={
                    "hazard_id": "dev-mini:noaa:test",
                    "impact_version": "intersects-v1",
                    "risk_lambda": 0.0,
                },
            ),
            registry=registry,
            risk_service=self.risk_service(),
        )

        self.assertEqual(response.shortest.edge_ids, response.safest.edge_ids)

    def test_request_requires_exactly_one_endpoint_mode_per_side(self) -> None:
        with self.assertRaisesRegex(ValueError, "origin"):
            RouteCompareRequest(
                data_pack="dev-mini",
                origin_node_id="1",
                origin={"lat": 29.75, "lon": -95.4},
                destination_node_id="6",
            )


if __name__ == "__main__":
    unittest.main()

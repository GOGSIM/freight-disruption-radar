from __future__ import annotations

import unittest
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import patch

from backend.app.routing import DATA_PACKS, RouterRegistry, compare_shortest_route
from backend.app.schemas import RouteCompareRequest


def fake_router_module(status: str = "ok"):
    class FakeRouterGraph:
        constructions = 0

        def __init__(self, *args):
            FakeRouterGraph.constructions += 1
            fake_router_module.last_args = args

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

    return SimpleNamespace(RouterGraph=FakeRouterGraph)


def fake_registry(router: SimpleNamespace) -> RouterRegistry:
    with patch("importlib.import_module", return_value=router):
        return RouterRegistry.from_data_packs({"dev-mini": DATA_PACKS["dev-mini"]})


class RoutingAdapterTests(unittest.TestCase):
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

from __future__ import annotations

import unittest
from types import SimpleNamespace
from unittest.mock import patch

from backend.app.routing import compare_shortest_route
from backend.app.schemas import RouteCompareRequest


def fake_router_module(status: str = "ok"):
    def shortest_path_from_snapshot(*args):
        fake_router_module.last_args = args
        source = args[-2]
        target = args[-1]
        if status != "ok":
            return {"status": status, "nodes": [], "edges": [], "distance_m": None}
        return {
            "status": "ok",
            "nodes": [source, 2, 3, target],
            "edges": [101, 103, 105],
            "distance_m": 3000.0,
        }

    return SimpleNamespace(shortest_path_from_snapshot=shortest_path_from_snapshot)


class RoutingAdapterTests(unittest.TestCase):
    def test_dev_mini_shortest_route_uses_cpp_binding(self) -> None:
        router = fake_router_module()
        with patch("importlib.import_module", return_value=router):
            response = compare_shortest_route(
                RouteCompareRequest(data_pack="dev-mini", origin_node_id=1, destination_node_id=6)
            )

        self.assertEqual(response.graph_version, "dev-mini-v1")
        self.assertEqual(response.shortest.edge_ids, [101, 103, 105])
        self.assertEqual(response.shortest.distance_m, 3000.0)
        self.assertEqual(response.safest.status, "unavailable")
        self.assertEqual(fake_router_module.last_args[0], "dev-mini")
        self.assertEqual(fake_router_module.last_args[1], "dev-mini-v1")
        self.assertEqual(fake_router_module.last_args[2], 1)
        self.assertEqual(fake_router_module.last_args[-2:], (1, 6))
        self.assertEqual(
            response.shortest.geometry,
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

    def test_coordinates_resolve_to_nearest_road_nodes(self) -> None:
        router = fake_router_module()
        with patch("importlib.import_module", return_value=router):
            response = compare_shortest_route(
                RouteCompareRequest(
                    data_pack="dev-mini",
                    origin={"lat": 29.7501, "lon": -95.4001},
                    destination={"lat": 29.7501, "lon": -95.3399},
                )
            )

        self.assertEqual(response.shortest.edge_ids, [101, 103, 105])
        self.assertEqual(fake_router_module.last_args[-2:], (1, 6))

    def test_unreachable_route_is_reported_from_cpp_status(self) -> None:
        router = fake_router_module(status="unreachable")
        with patch("importlib.import_module", return_value=router), self.assertRaisesRegex(
            ValueError,
            "unreachable",
        ):
            compare_shortest_route(
                RouteCompareRequest(data_pack="dev-mini", origin_node_id=1, destination_node_id=6)
            )

    def test_request_requires_exactly_one_endpoint_mode_per_side(self) -> None:
        with self.assertRaisesRegex(ValueError, "origin"):
            RouteCompareRequest(
                data_pack="dev-mini",
                origin_node_id=1,
                origin={"lat": 29.75, "lon": -95.4},
                destination_node_id=6,
            )


if __name__ == "__main__":
    unittest.main()

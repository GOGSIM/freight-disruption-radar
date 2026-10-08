"""Week 4 route adapter backed by the C++ router pybind module."""

from __future__ import annotations

import importlib
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from backend.app.schemas import (
    Coordinate,
    RouteCompareRequest,
    RouteComparisonResponse,
    RouteVariant,
)
from etl.providers.road_graph import (
    RoadGraphSnapshot,
    RoadNodeRecord,
    load_road_graph_snapshot,
)


ROOT = Path(__file__).resolve().parents[2]
DATA_PACKS = {
    "dev-mini": ROOT / "data" / "sample" / "dev-mini" / "manifest.yaml",
}
RISK_VERSION = "fixture-risk-v1"


class RouterBindingUnavailable(RuntimeError):
    """Raised when the pybind11 C++ router module is not importable."""


@dataclass
class RouterRegistryEntry:
    snapshot: RoadGraphSnapshot
    graph: Any | None = None


class RouterRegistry:
    def __init__(self, entries: dict[str, RouterRegistryEntry]) -> None:
        self._entries = entries

    @classmethod
    def from_data_packs(
        cls,
        data_packs: dict[str, Path] | None = None,
        *,
        preload_graphs: bool = True,
        strict: bool = False,
    ) -> "RouterRegistry":
        entries: dict[str, RouterRegistryEntry] = {}
        for data_pack, manifest_path in (data_packs or DATA_PACKS).items():
            snapshot = load_road_graph_snapshot(manifest_path)
            entry = RouterRegistryEntry(snapshot=snapshot)
            if preload_graphs:
                try:
                    entry.graph = _build_router_graph(snapshot)
                except RouterBindingUnavailable:
                    if strict:
                        raise
            entries[data_pack] = entry
        return cls(entries)

    def entry_for(self, data_pack: str) -> RouterRegistryEntry:
        try:
            return self._entries[data_pack]
        except KeyError as exc:
            raise ValueError(f"Unsupported data pack for local routing: {data_pack}") from exc

    def shortest_path(self, data_pack: str, source: int, target: int) -> dict[str, Any]:
        entry = self.entry_for(data_pack)
        if entry.graph is None:
            entry.graph = _build_router_graph(entry.snapshot)
        return dict(entry.graph.shortest_path(source, target))


def build_router_registry() -> RouterRegistry:
    return RouterRegistry.from_data_packs()


def compare_shortest_route(
    request: RouteCompareRequest,
    *,
    registry: RouterRegistry | None = None,
) -> RouteComparisonResponse:
    registry = registry or build_router_registry()
    entry = registry.entry_for(request.data_pack)
    snapshot = entry.snapshot
    origin_node_id = _resolve_node(
        snapshot,
        explicit_node_id=request.origin_node_id,
        coordinate=request.origin,
    )
    destination_node_id = _resolve_node(
        snapshot,
        explicit_node_id=request.destination_node_id,
        coordinate=request.destination,
    )
    route = registry.shortest_path(request.data_pack, origin_node_id, destination_node_id)
    if route["status"] in {"invalid_source", "invalid_target", "unreachable"}:
        raise ValueError(
            f"Route status {route['status']}: {origin_node_id} -> {destination_node_id}"
        )
    if route["status"] != "ok":
        raise ValueError(f"Unexpected router status: {route['status']}")

    variant = _variant_from_route(snapshot, route)
    return RouteComparisonResponse(
        shortest=variant,
        safest=RouteVariant(status="unavailable", reason="risk-aware routing starts in Week 6/7"),
        graph_version=snapshot.graph_version,
        risk_version=RISK_VERSION,
    )


def nearest_node(snapshot: RoadGraphSnapshot, coordinate: Coordinate) -> RoadNodeRecord:
    return min(
        snapshot.nodes,
        key=lambda node: (
            _haversine_m(coordinate.lat, coordinate.lon, node.lat, node.lon),
            node.node_id,
        ),
    )


def _resolve_node(
    snapshot: RoadGraphSnapshot,
    *,
    explicit_node_id: int | None,
    coordinate: Coordinate | None,
) -> int:
    node_ids = {node.node_id for node in snapshot.nodes}
    if explicit_node_id is not None:
        if explicit_node_id not in node_ids:
            raise ValueError(f"Unknown road node: {explicit_node_id}")
        return explicit_node_id
    if coordinate is not None:
        return nearest_node(snapshot, coordinate).node_id
    raise ValueError("Route endpoint must provide a node ID or coordinate")


def _build_router_graph(snapshot: RoadGraphSnapshot) -> Any:
    try:
        router = importlib.import_module("freight_router_py")
    except ImportError as exc:
        raise RouterBindingUnavailable(
            "freight_router_py is not installed; build the pybind11 router module"
        ) from exc

    try:
        graph_type = router.RouterGraph
    except AttributeError as exc:
        raise RouterBindingUnavailable(
            "freight_router_py.RouterGraph is not available; rebuild the pybind11 router module"
        ) from exc

    return graph_type(
        snapshot.data_pack_id,
        snapshot.graph_version,
        snapshot.network_release_id,
        snapshot.node_ids,
        snapshot.node_lat,
        snapshot.node_lon,
        snapshot.edge_ids,
        snapshot.edge_from,
        snapshot.edge_to,
        snapshot.edge_distance,
        snapshot.edge_base_risk,
    )


def _variant_from_route(snapshot: RoadGraphSnapshot, route: dict[str, Any]) -> RouteVariant:
    nodes = {node.node_id: node for node in snapshot.nodes}
    edges = {edge.edge_id: edge for edge in snapshot.edges}
    edge_ids = [int(edge_id) for edge_id in route["edges"]]
    node_ids = [int(node_id) for node_id in route["nodes"]]
    route_edges = [edges[edge_id] for edge_id in edge_ids]
    route_risk = route.get("weighted_risk")
    if route_risk is None:
        route_risk = _distance_weighted_risk(route_edges)
    max_risk = route.get("max_edge_risk")
    if max_risk is None:
        max_risk = max((edge.fixture_risk for edge in route_edges), default=0.0)
    geometry = None
    if len(node_ids) >= 2:
        geometry = {
            "type": "LineString",
            "coordinates": [[nodes[node_id].lon, nodes[node_id].lat] for node_id in node_ids],
        }
    return RouteVariant(
        status="ok",
        edge_ids=[str(edge_id) for edge_id in edge_ids],
        distance_m=float(route["distance_m"]),
        weighted_risk=round(float(route_risk), 6),
        max_edge_risk=round(float(max_risk), 6),
        geometry=geometry,
    )


def _distance_weighted_risk(edges: list[Any]) -> float:
    total_distance = sum(edge.distance_m for edge in edges)
    if total_distance == 0.0:
        return 0.0
    weighted = sum(edge.distance_m * edge.fixture_risk for edge in edges) / total_distance
    return round(weighted, 6)


def _haversine_m(lat_a: float, lon_a: float, lat_b: float, lon_b: float) -> float:
    radius_m = 6_371_000.0
    phi_a = math.radians(lat_a)
    phi_b = math.radians(lat_b)
    delta_phi = math.radians(lat_b - lat_a)
    delta_lambda = math.radians(lon_b - lon_a)
    a = (
        math.sin(delta_phi / 2) ** 2
        + math.cos(phi_a) * math.cos(phi_b) * math.sin(delta_lambda / 2) ** 2
    )
    return radius_m * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

"""Week 4 route adapter backed by the C++ router pybind module."""

from __future__ import annotations

import importlib
import math
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from backend.app import db
from backend.app.schemas import (
    Coordinate,
    RoadFeatureCollection,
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
    "osm-houston-downtown": (
        ROOT / "data" / "sample" / "osm-houston-downtown" / "manifest.yaml"
    ),
}
RISK_VERSIONS = {
    "dev-mini": "fixture-risk-v1",
    "osm-houston-downtown": "osm-road-class-proxy-v1",
}


class RouterBindingUnavailable(RuntimeError):
    """Raised when the pybind11 C++ router module is not importable."""


class UnknownDataPack(ValueError):
    """Raised when a request names a data pack that is not loaded."""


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
    ) -> RouterRegistry:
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
            raise UnknownDataPack(f"Unknown data pack: {data_pack}") from exc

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
        risk_version=RISK_VERSIONS[request.data_pack],
    )


def road_feature_collection(
    data_pack: str, *, registry: RouterRegistry
) -> RoadFeatureCollection:
    snapshot = registry.entry_for(data_pack).snapshot
    if _uses_postgis(snapshot):
        rows = db.road_features(snapshot.network_release_id, snapshot.graph_version)
        if len(rows) != snapshot.edge_count:
            raise ValueError(
                f"PostGIS road snapshot is incomplete for {data_pack}: "
                f"expected {snapshot.edge_count} edges, got {len(rows)}"
            )
        features = [
            {
                "type": "Feature",
                "properties": {
                    "edge_id": row["edge_id"],
                    "osm_way_id": row["osm_way_id"],
                    "road_class": row["road_class"],
                },
                "geometry": row["geometry"],
            }
            for row in rows
        ]
    else:
        features = [
            {
                "type": "Feature",
                "properties": {
                    "edge_id": str(edge.edge_id),
                    "osm_way_id": str(edge.osm_way_id) if edge.osm_way_id is not None else None,
                    "road_class": edge.road_class,
                },
                "geometry": {"type": "LineString", "coordinates": edge.geometry},
            }
            for edge in snapshot.edges
            if edge.geometry is not None
        ]
        if len(features) != snapshot.edge_count:
            raise ValueError(f"Road geometry is incomplete for data pack: {data_pack}")
    return RoadFeatureCollection(graph_version=snapshot.graph_version, features=features)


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
    explicit_node_id: str | None,
    coordinate: Coordinate | None,
) -> int:
    node_ids = {node.node_id for node in snapshot.nodes}
    if explicit_node_id is not None:
        node_id = int(explicit_node_id)
        if node_id not in node_ids:
            raise ValueError(f"Unknown road node: {explicit_node_id}")
        return node_id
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
    edges = {edge.edge_id: edge for edge in snapshot.edges}
    edge_ids = [int(edge_id) for edge_id in route["edges"]]
    route_edges = [edges[edge_id] for edge_id in edge_ids]
    route_risk = _distance_weighted_risk(route_edges)
    max_risk = round(max((edge.fixture_risk for edge in route_edges), default=0.0), 6)
    geometry = _route_geometry(snapshot, edge_ids)
    return RouteVariant(
        status="ok",
        edge_ids=[str(edge_id) for edge_id in edge_ids],
        distance_m=float(route["distance_m"]),
        weighted_risk=route_risk,
        max_edge_risk=max_risk,
        geometry=geometry,
    )


def _route_geometry(
    snapshot: RoadGraphSnapshot, edge_ids: list[int]
) -> dict[str, Any] | None:
    if not edge_ids:
        return None
    if _uses_postgis(snapshot):
        rows = db.route_edge_geometries(
            edge_ids, snapshot.network_release_id, snapshot.graph_version
        )
        if [int(row["edge_id"]) for row in rows] != edge_ids:
            raise ValueError("PostGIS route geometry does not match ordered C++ edge IDs")
        geometries = [row["geometry"]["coordinates"] for row in rows]
    else:
        edges = {edge.edge_id: edge for edge in snapshot.edges}
        geometries = []
        for edge_id in edge_ids:
            edge = edges[edge_id]
            if edge.geometry is None:
                raise ValueError(f"Road edge {edge_id} is missing geometry")
            geometries.append(edge.geometry)
    coordinates: list[list[float]] = []
    for raw_geometry in geometries:
        segment = [[float(lon), float(lat)] for lon, lat in raw_geometry]
        if not coordinates:
            coordinates.extend(segment)
        elif _same_position(coordinates[-1], segment[0]):
            coordinates.extend(segment[1:])
        elif _same_position(coordinates[-1], segment[-1]):
            coordinates.extend(reversed(segment[:-1]))
        else:
            raise ValueError("Ordered road edge geometries are not contiguous")
    return {"type": "LineString", "coordinates": coordinates}


def _same_position(left: list[float], right: list[float]) -> bool:
    return abs(left[0] - right[0]) < 1e-9 and abs(left[1] - right[1]) < 1e-9


def _postgis_enabled() -> bool:
    source = os.getenv("ROUTING_GEOMETRY_SOURCE", "auto")
    if source == "file":
        return False
    if source not in {"auto", "postgis"}:
        raise ValueError("ROUTING_GEOMETRY_SOURCE must be auto, file, or postgis")
    available = db.is_configured() and importlib.util.find_spec("psycopg") is not None
    if source == "postgis" and not available:
        raise ValueError("PostGIS route geometry was requested but DATABASE_URL is unavailable")
    return available


def _uses_postgis(snapshot: RoadGraphSnapshot) -> bool:
    return snapshot.data_pack_id != "dev-mini" and _postgis_enabled()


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

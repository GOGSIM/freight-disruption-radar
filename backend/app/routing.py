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
from etl.data_packs import ROUTABLE_MANIFESTS
from etl.eu_routing import configured_manifest
from etl.providers.road_graph import (
    RoadGraphSnapshot,
    RoadNodeRecord,
    load_road_graph_snapshot,
)
from ml.inference.service import RiskContextMismatch, RiskPredictionBatch, RiskServiceUnavailable

DATA_PACKS = ROUTABLE_MANIFESTS
RISK_VERSIONS = {
    "dev-mini": "fixture-risk-v1",
    "osm-houston-downtown": "osm-road-class-proxy-v1",
    "eu-nl-de-be-2024": "eu-risk-unavailable-v1",
}


class RouterBindingUnavailable(RuntimeError):
    """Raised when the pybind11 C++ router module is not importable."""


class UnknownDataPack(ValueError):
    """Raised when a request names a data pack that is not loaded."""


class RouteNotFound(ValueError):
    """Raised when valid endpoints have no route in the native graph."""


@dataclass
class RouterRegistryEntry:
    snapshot: RoadGraphSnapshot
    graph: Any | None = None


class RouterRegistry:
    def __init__(
        self, entries: dict[str, RouterRegistryEntry], *, manifests: dict[str, Path] | None = None
    ) -> None:
        for pack_id, entry in entries.items():
            if pack_id != entry.snapshot.data_pack_id:
                raise ValueError("Registry key does not match snapshot data_pack_id")
        self._entries = entries
        self.manifests = dict(DATA_PACKS if manifests is None else manifests)

    @classmethod
    def from_data_packs(
        cls,
        data_packs: dict[str, Path] | None = None,
        *,
        preload_graphs: bool = True,
        strict: bool = False,
    ) -> RouterRegistry:
        entries: dict[str, RouterRegistryEntry] = {}
        manifests = DATA_PACKS if data_packs is None else data_packs
        for data_pack, manifest_path in manifests.items():
            snapshot = load_road_graph_snapshot(manifest_path)
            if snapshot.data_pack_id != data_pack:
                raise ValueError("Registry key does not match snapshot data_pack_id")
            entry = RouterRegistryEntry(snapshot=snapshot)
            if preload_graphs:
                try:
                    entry.graph = _build_router_graph(snapshot)
                except RouterBindingUnavailable:
                    if strict:
                        raise
            entries[data_pack] = entry
        return cls(entries, manifests=manifests)

    def entry_for(self, data_pack: str) -> RouterRegistryEntry:
        try:
            return self._entries[data_pack]
        except KeyError as exc:
            raise UnknownDataPack(f"Unknown data pack: {data_pack}") from exc

    def check_native_ready(self) -> None:
        """Check every configured graph without assuming a particular pack or node ID."""
        if not self._entries:
            raise RouterBindingUnavailable("No routing graphs are configured")
        for data_pack, entry in self._entries.items():
            if not entry.snapshot.nodes:
                raise RouterBindingUnavailable(f"Routing graph has no nodes: {data_pack}")
            if entry.graph is None:
                entry.graph = _build_router_graph(entry.snapshot)
            if not all(
                callable(getattr(entry.graph, name, None))
                for name in (
                    "shortest_path",
                    "astar_path",
                    "shortest_path_with_risk",
                    "risk_aware_path",
                )
            ):
                raise RouterBindingUnavailable(f"Native routing methods are missing: {data_pack}")
            node_id = entry.snapshot.nodes[0].node_id
            if self.shortest_path(data_pack, node_id, node_id).get("status") != "ok":
                raise RouterBindingUnavailable(f"Native routing self-check failed: {data_pack}")

    def shortest_path(
        self, data_pack: str, source: int, target: int | tuple[int, ...]
    ) -> dict[str, Any]:
        entry = self.entry_for(data_pack)
        if entry.graph is None:
            entry.graph = _build_router_graph(entry.snapshot)
        if isinstance(target, tuple):
            method = getattr(entry.graph, "shortest_path_to_any", None)
            if not callable(method):
                raise RouterBindingUnavailable("Rebuild native module for endpoint state sets")
            return dict(method(source, target))
        return dict(entry.graph.shortest_path(source, target))

    def compare_with_risk(
        self,
        data_pack: str,
        source: int,
        target: int | tuple[int, ...],
        overlay: dict[int, float],
        risk_lambda: float,
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        entry = self.entry_for(data_pack)
        known_edges = {edge.edge_id for edge in entry.snapshot.edges}
        unknown_edges = sorted(set(overlay).difference(known_edges))
        if unknown_edges:
            raise ValueError(f"risk overlay contains unknown edge IDs: {unknown_edges}")
        if any(not math.isfinite(value) or not 0.0 <= value <= 1.0 for value in overlay.values()):
            raise ValueError("risk overlay probabilities must be finite and within [0, 1]")
        if entry.graph is None:
            entry.graph = _build_router_graph(entry.snapshot)
        suffix = "_to_any" if isinstance(target, tuple) else ""
        shortest_method = getattr(entry.graph, "shortest_path_with_risk" + suffix, None)
        safest_method = getattr(entry.graph, "risk_aware_path" + suffix, None)
        if shortest_method is None or safest_method is None:
            raise RouterBindingUnavailable(
                "freight_router_py does not expose the Week 7 risk overlay contract"
            )
        edge_ids = sorted(overlay)
        probabilities = [overlay[edge_id] for edge_id in edge_ids]
        shortest = dict(shortest_method(source, target, edge_ids, probabilities))
        safest = dict(safest_method(source, target, edge_ids, probabilities, risk_lambda))
        return shortest, safest


def build_router_registry() -> RouterRegistry:
    manifests = dict(DATA_PACKS)
    eu_manifest = configured_manifest()
    if eu_manifest is not None:
        manifests["eu-nl-de-be-2024"] = eu_manifest
    return RouterRegistry.from_data_packs(manifests)


def compare_shortest_route(
    request: RouteCompareRequest,
    *,
    registry: RouterRegistry | None = None,
    risk_service: Any | None = None,
) -> RouteComparisonResponse:
    registry = registry or build_router_registry()
    if request.scenario_id is not None:
        raise RouterBindingUnavailable("Scenario requests require the Scenario API orchestration")
    if request.data_pack == "eu-nl-de-be-2024" and request.risk_context is not None:
        raise RiskServiceUnavailable(
            "EU risk inference is unavailable: no validated EU feature calculation or model"
        )
    entry = registry.entry_for(request.data_pack)
    snapshot = entry.snapshot
    origin_node_id = _resolve_node(
        snapshot,
        explicit_node_id=request.origin_node_id,
        coordinate=request.origin,
    )
    destination_node_id = _resolve_destination(
        snapshot,
        explicit_node_id=request.destination_node_id,
        coordinate=request.destination,
    )
    prediction: RiskPredictionBatch | None = None
    if request.risk_context is None:
        route = registry.shortest_path(request.data_pack, origin_node_id, destination_node_id)
        _require_route(route, origin_node_id, destination_node_id)
        shortest = _variant_from_route(snapshot, route)
        safest = RouteVariant(
            status="unavailable", reason="risk-aware routing requires risk_context"
        )
        risk_version = RISK_VERSIONS.get(request.data_pack, "graph-base-risk-v1")
    else:
        if risk_service is None:
            raise RouterBindingUnavailable("risk service is not configured")
        prediction = risk_service.predict(
            data_pack=request.data_pack,
            hazard_id=request.risk_context.hazard_id,
            graph_version=snapshot.graph_version,
            impact_version=request.risk_context.impact_version,
            model_version=request.risk_context.model_version,
        )
        expected_context = (
            request.data_pack,
            request.risk_context.hazard_id,
            snapshot.graph_version,
            request.risk_context.impact_version,
        )
        actual_context = (
            prediction.data_pack,
            prediction.hazard_id,
            prediction.graph_version,
            prediction.impact_version,
        )
        if actual_context != expected_context:
            detail = (
                f"risk prediction context mismatch: expected={expected_context}, "
                f"actual={actual_context}"
            )
            raise RiskContextMismatch(detail)
        shortest_route, safest_route = registry.compare_with_risk(
            request.data_pack,
            origin_node_id,
            destination_node_id,
            prediction.overlay(),
            request.risk_context.risk_lambda,
        )
        _require_route(shortest_route, origin_node_id, destination_node_id)
        _require_route(safest_route, origin_node_id, destination_node_id)
        shortest = _variant_from_route(snapshot, shortest_route)
        safest = _variant_from_route(snapshot, safest_route)
        risk_version = prediction.model_version
    return RouteComparisonResponse(
        shortest=shortest,
        safest=safest,
        graph_version=snapshot.graph_version,
        risk_version=risk_version,
    )


def _require_route(route: dict[str, Any], source: int, target: int) -> None:
    if route["status"] == "unreachable":
        raise RouteNotFound(f"Route is unreachable: {source} -> {target}")
    if route["status"] in {"invalid_source", "invalid_target"}:
        raise ValueError(f"Route status {route['status']}: {source} -> {target}")
    if route["status"] != "ok":
        raise ValueError(f"Unexpected router status: {route['status']}")


def road_feature_collection(data_pack: str, *, registry: RouterRegistry) -> RoadFeatureCollection:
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
    if snapshot.coordinate_endpoints:
        return nearest_endpoint(snapshot, coordinate).start_node
    return min(
        snapshot.nodes,
        key=lambda node: (
            _haversine_m(coordinate.lat, coordinate.lon, node.lat, node.lon),
            node.node_id,
        ),
    )


def nearest_endpoint(snapshot: RoadGraphSnapshot, coordinate: Coordinate):
    return min(
        snapshot.coordinate_endpoints,
        key=lambda endpoint: (
            _haversine_m(
                coordinate.lat, coordinate.lon, endpoint.start_node.lat, endpoint.start_node.lon
            ),
            endpoint.physical_node_id,
        ),
    )


def _resolve_destination(snapshot, *, explicit_node_id, coordinate):
    if explicit_node_id is None and coordinate is not None and snapshot.coordinate_endpoints:
        return nearest_endpoint(snapshot, coordinate).arrival_node_ids
    return _resolve_node(snapshot, explicit_node_id=explicit_node_id, coordinate=coordinate)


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

    graph = graph_type(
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
    try:
        actual = (graph.data_pack_id, graph.graph_version, graph.network_release_id)
    except AttributeError as exc:
        raise RouterBindingUnavailable(
            "freight_router_py lacks graph metadata; rebuild the native module"
        ) from exc
    expected = (snapshot.data_pack_id, snapshot.graph_version, snapshot.network_release_id)
    if actual != expected:
        raise ValueError("Native graph identity does not match the loaded snapshot")
    if snapshot.coordinate_endpoints and not all(
        callable(getattr(graph, name, None))
        for name in (
            "shortest_path_to_any",
            "astar_path_to_any",
            "shortest_path_with_risk_to_any",
            "risk_aware_path_to_any",
        )
    ):
        raise RouterBindingUnavailable("Rebuild native module for endpoint state sets")
    return graph


def _variant_from_route(snapshot: RoadGraphSnapshot, route: dict[str, Any]) -> RouteVariant:
    edges = {edge.edge_id: edge for edge in snapshot.edges}
    edge_ids = [int(edge_id) for edge_id in route["edges"]]
    route_edges = [edges[edge_id] for edge_id in edge_ids]
    route_risk = route.get("weighted_risk")
    if route_risk is None:
        route_risk = _distance_weighted_risk(route_edges)
    max_risk = route.get("max_edge_risk")
    if max_risk is None:
        max_risk = max((edge.fixture_risk for edge in route_edges), default=0.0)
    route_risk = round(float(route_risk), 6)
    max_risk = round(float(max_risk), 6)
    geometry = _route_geometry(snapshot, edge_ids)
    return RouteVariant(
        status="ok",
        edge_ids=[str(edge_id) for edge_id in edge_ids],
        distance_m=float(route["distance_m"]),
        weighted_risk=route_risk,
        max_edge_risk=max_risk,
        geometry=geometry,
    )


def _route_edge_geometries(
    snapshot: RoadGraphSnapshot, edge_ids: list[int]
) -> list[dict[str, Any]]:
    """Orient each stored shape by its directed graph endpoints, including the first edge."""
    if not edge_ids:
        return []
    edges = {edge.edge_id: edge for edge in snapshot.edges}
    positions = {node.node_id: [node.lon, node.lat] for node in snapshot.nodes}
    if _uses_postgis(snapshot):
        rows = db.route_edge_geometries(
            edge_ids, snapshot.network_release_id, snapshot.graph_version
        )
        if [int(row["edge_id"]) for row in rows] != edge_ids:
            raise ValueError("PostGIS route geometry does not match ordered C++ edge IDs")
        geometries = [row["geometry"]["coordinates"] for row in rows]
    else:
        geometries = []
        for edge_id in edge_ids:
            edge = edges[edge_id]
            if edge.geometry is None:
                raise ValueError(f"Road edge {edge_id} is missing geometry")
            geometries.append(edge.geometry)
    result = []
    for edge_id, raw_geometry in zip(edge_ids, geometries, strict=True):
        edge = edges[edge_id]
        segment = [[float(lon), float(lat)] for lon, lat in raw_geometry]
        origin, destination = positions[edge.from_node], positions[edge.to_node]
        if _same_position(segment[0], origin) and _same_position(segment[-1], destination):
            pass
        elif _same_position(segment[-1], origin) and _same_position(segment[0], destination):
            segment.reverse()
        else:
            raise ValueError(f"Road edge {edge_id} geometry does not match directed endpoints")
        result.append({"type": "LineString", "coordinates": segment})
    return result


def _route_geometry(snapshot: RoadGraphSnapshot, edge_ids: list[int]) -> dict[str, Any] | None:
    if not edge_ids:
        return None
    coordinates: list[list[float]] = []
    for geometry in _route_edge_geometries(snapshot, edge_ids):
        segment = geometry["coordinates"]
        if not coordinates:
            coordinates.extend(segment)
        elif _same_position(coordinates[-1], segment[0]):
            coordinates.extend(segment[1:])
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
    if (
        os.getenv("ROUTING_GEOMETRY_SOURCE", "auto") == "auto"
        and snapshot.road_geometry_source == "file"
    ):
        return False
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

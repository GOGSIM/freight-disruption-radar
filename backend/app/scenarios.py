"""Local-demo Scenario API and request-scoped route orchestration."""

from __future__ import annotations

import math
import os
from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt, field_validator, model_validator

from backend.app import db, routing, scenario_store
from backend.app.schemas import RouteCompareRequest, RouteComparisonResponse, RouteVariant
from ml.inference.service import RiskContextMismatch, RiskEntityNotFound, RiskServiceUnavailable

router = APIRouter(prefix="/api/v1/scenarios", tags=["scenarios"])
MAX_EDGES = 500


class EdgeSelection(BaseModel):
    model_config = ConfigDict(extra="forbid")

    data_pack: str = Field(min_length=1)
    graph_version: str = Field(min_length=1)
    edge_ids: list[str] = Field(default_factory=list, max_length=MAX_EDGES)
    polygon: dict[str, Any] | None = None

    @model_validator(mode="after")
    def require_selection(self):
        if not self.edge_ids and self.polygon is None:
            raise ValueError("Select edge IDs or a polygon")
        return self


class ResolvedEdges(BaseModel):
    model_config = ConfigDict(extra="forbid")

    data_pack: str
    graph_version: str
    network_release_id: StrictInt
    edge_ids: list[str]


class EdgeOverride(BaseModel):
    model_config = ConfigDict(extra="forbid")

    edge_id: str
    blocked: StrictBool = False
    risk_override: float | None = Field(default=None, ge=0, le=1, allow_inf_nan=False)

    @field_validator("risk_override", mode="before")
    @classmethod
    def require_numeric_risk(cls, value):
        if value is not None and type(value) not in (int, float):
            raise ValueError("risk_override must be a JSON number")
        return value

    @model_validator(mode="after")
    def require_action(self):
        if self.blocked == (self.risk_override is not None):
            raise ValueError("Specify exactly one of blocked=true or risk_override")
        return self


class ScenarioCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=80)
    data_pack: str = Field(min_length=1)
    graph_version: str = Field(min_length=1)
    network_release_id: StrictInt
    overrides: list[EdgeOverride] = Field(min_length=1, max_length=MAX_EDGES)


class ScenarioRecord(ScenarioCreate):
    id: str
    created_at: datetime


class ScenarioResult(BaseModel):
    id: str
    scenario_id: str
    status: Literal["ok", "unreachable"]
    graph_version: str
    risk_version: str
    request: dict[str, Any]
    response: dict[str, Any]
    created_at: datetime


def _enabled(request: Request) -> None:
    if os.getenv("SCENARIO_WRITE_ENABLED") != "1" or os.getenv("APP_ENV") != "development":
        raise HTTPException(503, "Scenario API is available only in local development")
    if not db.is_configured():
        raise HTTPException(503, "Scenario API requires PostgreSQL")
    origin = request.headers.get("origin")
    allowed = os.getenv(
        "SCENARIO_ALLOWED_ORIGINS",
        "http://localhost:8080,http://127.0.0.1:8080,"
        "http://localhost:5173,http://127.0.0.1:5173",
    ).split(",")
    if origin and origin not in allowed:
        raise HTTPException(403, "Scenario API rejects this browser origin")


def _snapshot(request: Request, data_pack: str, graph_version: str):
    try:
        snapshot = request.app.state.router_registry.entry_for(data_pack).snapshot
    except routing.UnknownDataPack as exc:
        raise HTTPException(404, str(exc)) from exc
    if snapshot.graph_version != graph_version:
        raise HTTPException(409, "Scenario graph version does not match loaded snapshot")
    return snapshot


def _edge_id(value: str) -> int:
    from backend.app.schemas import _is_canonical_int64_string

    if not _is_canonical_int64_string(value):
        raise HTTPException(422, "Edge ID must be a canonical signed int64 string")
    return int(value)


def _ring(polygon: dict[str, Any]) -> list[tuple[float, float]]:
    if not isinstance(polygon, dict) or set(polygon) != {"type", "coordinates"}:
        raise HTTPException(422, "Expected a GeoJSON Polygon")
    if polygon["type"] != "Polygon":
        raise HTTPException(422, "Expected a GeoJSON Polygon")
    raw = polygon["coordinates"]
    if not isinstance(raw, list) or len(raw) != 1:
        raise HTTPException(422, "Polygon must have one exterior ring and no holes")
    raw_ring = raw[0]
    if not isinstance(raw_ring, list) or not 4 <= len(raw_ring) <= 129:
        raise HTTPException(422, "Polygon ring must contain 4–129 positions")
    points = []
    for pair in raw_ring:
        if (not isinstance(pair, list) or len(pair) != 2
                or any(isinstance(n, bool) or not isinstance(n, (int, float)) for n in pair)):
            raise HTTPException(422, "Invalid polygon position")
        lon, lat = pair
        if not math.isfinite(lon) or not math.isfinite(lat) or not -180 <= lon <= 180 or not -90 <= lat <= 90:
            raise HTTPException(422, "Polygon coordinates must be finite WGS84")
        points.append((float(lon), float(lat)))
    if points[0] != points[-1] or len(set(points[:-1])) < 3:
        raise HTTPException(422, "Polygon ring must be closed and non-degenerate")
    if max(p[0] for p in points) - min(p[0] for p in points) > 180:
        raise HTTPException(422, "Antimeridian-crossing polygons are unsupported")
    if abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(points, points[1:]))) < 1e-12:
        raise HTTPException(422, "Polygon has zero area")
    segments = list(zip(points, points[1:]))
    for i, (a, b) in enumerate(segments):
        for j, (c, d) in enumerate(segments):
            if j <= i + 1 or (i == 0 and j == len(segments) - 1):
                continue
            if _segments_intersect(a, b, c, d):
                raise HTTPException(422, "Polygon self-intersects")
    return points


def _orientation(a, b, c):
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _on_segment(a, b, p):
    return abs(_orientation(a, b, p)) <= 1e-12 and (
        min(a[0], b[0]) - 1e-12 <= p[0] <= max(a[0], b[0]) + 1e-12
        and min(a[1], b[1]) - 1e-12 <= p[1] <= max(a[1], b[1]) + 1e-12
    )


def _segments_intersect(a, b, c, d):
    if any((_on_segment(a, b, p) for p in (c, d))) or any(
        (_on_segment(c, d, p) for p in (a, b))
    ):
        return True
    return (_orientation(a, b, c) > 0) != (_orientation(a, b, d) > 0) and (
        (_orientation(c, d, a) > 0) != (_orientation(c, d, b) > 0)
    )


def _inside(point, ring):
    inside = False
    for a, b in zip(ring, ring[1:]):
        if _on_segment(a, b, point):
            return True
        if (a[1] > point[1]) != (b[1] > point[1]):
            crossing = (b[0] - a[0]) * (point[1] - a[1]) / (b[1] - a[1]) + a[0]
            if point[0] < crossing:
                inside = not inside
    return inside


def _edge_intersects(edge, ring, bounds):
    geometry = edge.geometry
    if geometry is None:
        return False
    if all(p[0] < bounds[0] for p in geometry) or all(p[0] > bounds[2] for p in geometry):
        return False
    if all(p[1] < bounds[1] for p in geometry) or all(p[1] > bounds[3] for p in geometry):
        return False
    for a, b in zip(geometry, geometry[1:]):
        if _inside(a, ring) or _inside(b, ring):
            return True
        if any(_segments_intersect(a, b, c, d) for c, d in zip(ring, ring[1:])):
            return True
    return False


@router.post("/resolve-edges", response_model=ResolvedEdges)
def resolve_edges(payload: EdgeSelection, request: Request):
    _enabled(request)
    snapshot = _snapshot(request, payload.data_pack, payload.graph_version)
    known = {edge.edge_id for edge in snapshot.edges}
    selected = set()
    for raw in payload.edge_ids:
        edge_id = _edge_id(raw)
        if edge_id not in known:
            raise HTTPException(422, f"Unknown edge ID: {raw}")
        if edge_id in selected:
            raise HTTPException(422, f"Duplicate edge ID: {raw}")
        selected.add(edge_id)
    if payload.polygon is not None:
        ring = _ring(payload.polygon)
        bounds = (
            min(p[0] for p in ring), min(p[1] for p in ring),
            max(p[0] for p in ring), max(p[1] for p in ring),
        )
        for edge in snapshot.edges:
            if _edge_intersects(edge, ring, bounds):
                selected.add(edge.edge_id)
                if len(selected) > MAX_EDGES:
                    raise HTTPException(422, "Selection exceeds 500 edges")
    if not selected:
        raise HTTPException(422, "Selection has no road edges")
    return ResolvedEdges(
        data_pack=payload.data_pack, graph_version=snapshot.graph_version,
        network_release_id=snapshot.network_release_id,
        edge_ids=[str(edge_id) for edge_id in sorted(selected)],
    )


@router.post("", response_model=ScenarioRecord, status_code=201)
def create_scenario(payload: ScenarioCreate, request: Request):
    _enabled(request)
    snapshot = _snapshot(request, payload.data_pack, payload.graph_version)
    if payload.network_release_id != snapshot.network_release_id:
        raise HTTPException(409, "Scenario network release does not match loaded snapshot")
    if not payload.name.strip():
        raise HTTPException(422, "Scenario name cannot be blank")
    known = {edge.edge_id for edge in snapshot.edges}
    seen = set()
    for override in payload.overrides:
        edge_id = _edge_id(override.edge_id)
        if edge_id not in known or edge_id in seen:
            raise HTTPException(422, "Unknown or duplicate scenario edge ID")
        if override.risk_override is not None and payload.data_pack != "dev-mini":
            approved = getattr(request.app.state.risk_service, "approved_data_packs", set())
            if payload.data_pack != "osm-houston-downtown" or payload.data_pack not in approved:
                raise HTTPException(422, "Risk override requires an approved risk model")
        seen.add(edge_id)
    try:
        return scenario_store.create_scenario(payload.model_dump())
    except db.DatabaseUnavailable as exc:
        raise HTTPException(503, str(exc)) from exc


@router.get("/{scenario_id}", response_model=ScenarioRecord)
def get_scenario(scenario_id: UUID, request: Request):
    _enabled(request)
    try:
        row = scenario_store.get_scenario(str(scenario_id))
    except db.DatabaseUnavailable as exc:
        raise HTTPException(503, str(exc)) from exc
    if row is None:
        raise HTTPException(404, "Scenario not found")
    return row


@router.get("/{scenario_id}/results/{result_id}", response_model=ScenarioResult)
def get_scenario_result(scenario_id: UUID, result_id: UUID, request: Request):
    _enabled(request)
    try:
        row = scenario_store.get_result(str(scenario_id), str(result_id))
    except db.DatabaseUnavailable as exc:
        raise HTTPException(503, str(exc)) from exc
    if row is None:
        raise HTTPException(404, "Scenario result not found")
    return row


def run_scenario_route(payload: RouteCompareRequest, request: Request, response: Response):
    """Return the unchanged route shape, saving a scenario result per request."""
    _enabled(request)
    try:
        scenario_id = str(UUID(payload.scenario_id))
    except (ValueError, TypeError) as exc:
        raise HTTPException(422, "scenario_id must be a UUID") from exc
    try:
        scenario = scenario_store.get_scenario(scenario_id)
    except db.DatabaseUnavailable as exc:
        raise HTTPException(503, str(exc)) from exc
    if scenario is None:
        raise HTTPException(404, "Scenario not found")
    registry = request.app.state.router_registry
    snapshot = _snapshot(request, payload.data_pack, scenario["graph_version"])
    if scenario["data_pack"] != payload.data_pack or scenario["network_release_id"] != snapshot.network_release_id:
        raise HTTPException(409, "Scenario graph identity does not match request")
    known = {edge.edge_id for edge in snapshot.edges}
    if any(int(item["edge_id"]) not in known for item in scenario["overrides"]):
        raise HTTPException(409, "Scenario edges do not belong to loaded graph")
    blocked = [int(item["edge_id"]) for item in scenario["overrides"] if item["blocked"]]
    manual_risk = {
        int(item["edge_id"]): item["risk_override"]
        for item in scenario["overrides"] if item["risk_override"] is not None
    }
    if manual_risk and payload.risk_context is None:
        raise HTTPException(422, "Scenario risk overrides require risk_context")
    if payload.risk_context is not None and payload.data_pack != "dev-mini":
        approved = getattr(request.app.state.risk_service, "approved_data_packs", set())
        if payload.data_pack != "osm-houston-downtown" or payload.data_pack not in approved:
            raise HTTPException(503, "Risk inference is unavailable for this data pack")
    try:
        source = routing._resolve_node(snapshot, explicit_node_id=payload.origin_node_id,
                                       coordinate=payload.origin)
        target = routing._resolve_destination(snapshot, explicit_node_id=payload.destination_node_id,
                                              coordinate=payload.destination)
        entry = registry.entry_for(payload.data_pack)
        if entry.graph is None:
            entry.graph = routing._build_router_graph(snapshot)
        method = getattr(entry.graph, "scenario_path", None)
        if not callable(method):
            raise routing.RouterBindingUnavailable("Native scenario overlay is unavailable")
        targets = list(target) if isinstance(target, tuple) else [target]
        overlay = {}
        risk_version = routing.RISK_VERSIONS.get(payload.data_pack, "graph-base-risk-v1")
        if payload.risk_context is not None:
            context = payload.risk_context
            prediction = request.app.state.risk_service.predict(
                data_pack=payload.data_pack, hazard_id=context.hazard_id,
                graph_version=snapshot.graph_version, impact_version=context.impact_version,
                model_version=context.model_version,
            )
            if (prediction.data_pack, prediction.hazard_id, prediction.graph_version,
                    prediction.impact_version) != (
                    payload.data_pack, context.hazard_id, snapshot.graph_version,
                    context.impact_version):
                raise RiskContextMismatch("Scenario risk context does not match prediction")
            overlay = prediction.overlay()
            risk_version = prediction.model_version
        overlay.update(manual_risk)
        edge_ids = sorted(overlay)
        probabilities = [overlay[edge_id] for edge_id in edge_ids]
        risk_lambda = payload.risk_context.risk_lambda if payload.risk_context else 0.0
        shortest_route = dict(method(source, targets, blocked, edge_ids, probabilities,
                                     risk_lambda, False))
        safest_route = (dict(method(source, targets, blocked, edge_ids, probabilities,
                                  risk_lambda, True)) if payload.risk_context else None)
        if shortest_route["status"] == "unreachable" or (
                safest_route is not None and safest_route["status"] == "unreachable"):
            result_id = scenario_store.save_result(
                scenario_id, "unreachable", snapshot.graph_version, risk_version,
                payload.model_dump(mode="json"),
                {"reason": "Route is unreachable under scenario overrides"},
            )
            response.headers["X-Scenario-Result-ID"] = result_id
            raise HTTPException(404, "Route is unreachable under scenario overrides",
                                headers={"X-Scenario-Result-ID": result_id})
        routing._require_route(shortest_route, source, targets[0])
        shortest = routing._variant_from_route(snapshot, shortest_route)
        if safest_route is None:
            safest = RouteVariant(status="unavailable", reason="risk-aware routing requires risk_context")
        else:
            routing._require_route(safest_route, source, targets[0])
            safest = routing._variant_from_route(snapshot, safest_route)
        comparison = RouteComparisonResponse(
            shortest=shortest, safest=safest, graph_version=snapshot.graph_version,
            risk_version=risk_version,
        )
        result_id = scenario_store.save_result(
            scenario_id, "ok", snapshot.graph_version, risk_version,
            payload.model_dump(mode="json"), comparison.model_dump(mode="json"),
        )
        response.headers["X-Scenario-Result-ID"] = result_id
        return comparison
    except (db.DatabaseUnavailable, routing.RouterBindingUnavailable, RiskServiceUnavailable) as exc:
        raise HTTPException(503, str(exc)) from exc
    except RiskContextMismatch as exc:
        raise HTTPException(409, str(exc)) from exc
    except RiskEntityNotFound as exc:
        raise HTTPException(404, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc

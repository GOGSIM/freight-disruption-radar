"""W12 additive routing consumer: one captured prediction, real native trace.

Model registry/calibration/explanations remain service-owner capabilities.
This boundary never invents their metadata or changes the frozen compare API.
"""

from __future__ import annotations

import hashlib
import json
import math
from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from backend.app import db, routing, scenario_store, scenarios
from backend.app.routing_preconditions import routing_preconditions
from backend.app.schemas import (
    EdgeRiskPredictionResponse,
    LineStringGeometry,
    RiskRouteContext,
    RouteCompareRequest,
    RouteComparisonResponse,
    RouteVariant,
)
from ml.inference.service import RiskContextMismatch, RiskEntityNotFound, RiskServiceUnavailable

router = APIRouter(prefix="/api/v1/routes", tags=["routing"])


class DiagnosticRiskContext(RiskRouteContext):
    @field_validator("risk_lambda", mode="before")
    @classmethod
    def real_lambda(cls, value):
        if type(value) not in (int, float):
            raise ValueError("risk_lambda must be a JSON number")
        return value


class DiagnosticRequest(RouteCompareRequest):
    risk_context: DiagnosticRiskContext | None = None


class Segment(BaseModel):
    model_config = ConfigDict(extra="forbid")
    ordinal: int = Field(ge=0)
    edge_id: str
    from_node_id: str
    to_node_id: str
    distance_m: float = Field(ge=0, allow_inf_nan=False)
    base_risk: float = Field(ge=0, le=1, allow_inf_nan=False)
    model_risk: float | None = Field(ge=0, le=1, allow_inf_nan=False)
    manual_risk: float | None = Field(ge=0, le=1, allow_inf_nan=False)
    effective_risk: float = Field(ge=0, le=1, allow_inf_nan=False)
    source: Literal["base", "model", "scenario"]
    objective_cost: float = Field(ge=0, allow_inf_nan=False)
    geometry: LineStringGeometry

    @field_validator("edge_id", "from_node_id", "to_node_id")
    @classmethod
    def canonical_id(cls, value):
        return EdgeRiskPredictionResponse.validate_edge_id(value)

    @model_validator(mode="after")
    def check_source(self):
        source, value = (
            ("scenario", self.manual_risk)
            if self.manual_risk is not None
            else ("model", self.model_risk)
            if self.model_risk is not None
            else ("base", self.base_risk)
        )
        if self.source != source or self.effective_risk != value:
            raise ValueError("segment risk source/value mismatch")
        return self


class Segments(BaseModel):
    model_config = ConfigDict(extra="forbid")
    shortest: list[Segment]
    safest: list[Segment]


class DiagnosticBranch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["ok", "unreachable"]
    comparison: RouteComparisonResponse | None
    segments: Segments

    @model_validator(mode="after")
    def validate_trace(self):
        if self.status == "unreachable":
            if self.comparison is not None or self.segments.shortest or self.segments.safest:
                raise ValueError("unreachable has no geometry or trace")
            return self
        if self.comparison is None:
            raise ValueError("successful branch requires comparison")
        for name in ("shortest", "safest"):
            variant = getattr(self.comparison, name)
            segments = getattr(self.segments, name)
            if variant.status != "ok":
                if segments:
                    raise ValueError("unavailable variant has no trace")
                continue
            if variant.edge_ids != [s.edge_id for s in segments]:
                raise ValueError("trace must match path order")
            if any(s.ordinal != i for i, s in enumerate(segments)):
                raise ValueError("trace ordinal mismatch")
            if not math.isclose(
                sum(s.distance_m for s in segments), variant.distance_m, rel_tol=1e-9, abs_tol=1e-6
            ):
                raise ValueError("trace distance mismatch")
        return self


class DiagnosticContext(BaseModel):
    model_config = ConfigDict(extra="forbid")
    calculation_id: UUID
    data_pack: str
    graph_version: str
    network_release_id: int
    scenario_id: UUID | None
    model_version: str
    risk_lambda: float = Field(ge=0, allow_inf_nan=False)
    batch_fingerprint: str | None
    predicted_at: datetime | None
    feature_schema_version: str | None
    hazard_id: str | None
    impact_version: str | None
    request: DiagnosticRequest
    lineage_status: Literal["incomplete", "base-only"]
    source_release_id: None = None
    feature_calculation_id: None = None
    registry_entry_id: None = None
    calibration_version: None = None
    explanation_status: Literal["unavailable"] = "unavailable"


class DiagnosticResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: Literal["route-risk-diagnostics-v1"] = "route-risk-diagnostics-v1"
    context: DiagnosticContext
    baseline: DiagnosticBranch
    scenario: DiagnosticBranch | None


def _branch(snapshot, native, risk_version, aware):
    route = native["shortest"]["route"]
    if route["status"] == "unreachable":
        return DiagnosticBranch(
            status="unreachable", comparison=None, segments=Segments(shortest=[], safest=[])
        )
    if route["status"] != "ok":
        raise ValueError(f"native route status: {route['status']}")
    variants, traces = {}, {}
    for name in ("shortest", "safest"):
        if name == "safest" and not aware:
            variants[name] = RouteVariant(status="unavailable", reason="risk_context required")
            traces[name] = []
            continue
        result = native[name]
        if result["route"]["status"] != "ok":
            raise ValueError("native variants disagree on reachability")
        variants[name] = routing._variant_from_route(snapshot, result["route"])
        traces[name] = []
        geometries = routing._route_edge_geometries(
            snapshot, [int(segment["edge_id"]) for segment in result["segments"]]
        )
        for segment, geometry in zip(result["segments"], geometries, strict=True):
            value = dict(segment)
            for key in ("edge_id", "from_node_id", "to_node_id"):
                value[key] = str(value[key])
            value["geometry"] = geometry
            traces[name].append(Segment.model_validate(value))
    return DiagnosticBranch(
        status="ok",
        comparison=RouteComparisonResponse(
            **variants, graph_version=snapshot.graph_version, risk_version=risk_version
        ),
        segments=Segments(**traces),
    )


def calculate(
    payload: RouteCompareRequest, request: Request, *, expected_identity=None
) -> DiagnosticResponse:
    if payload.data_pack == "eu-nl-de-be-2024" and payload.risk_context is not None:
        raise RiskServiceUnavailable("EU risk inference is unavailable")
    registry = request.app.state.router_registry
    entry = registry.entry_for(payload.data_pack)
    snapshot = entry.snapshot
    record = None
    if payload.scenario_id is not None:
        scenarios._enabled(request)
        scenario_id = str(UUID(payload.scenario_id))
        record = scenario_store.get_scenario(scenario_id)
        if record is None:
            raise RiskEntityNotFound("Scenario not found")
        if (record["data_pack"], record["graph_version"], record["network_release_id"]) != (
            payload.data_pack,
            snapshot.graph_version,
            snapshot.network_release_id,
        ):
            raise RiskContextMismatch("Scenario snapshot mismatch")
    if payload.risk_context is not None and payload.data_pack != "dev-mini":
        raise RiskServiceUnavailable("ML risk diagnostics is supported only for dev-mini")
    source, target = routing.route_endpoints(
        registry,
        snapshot,
        payload,
        expected_identity=expected_identity,
    )
    targets = list(target) if isinstance(target, tuple) else [target]
    known = {edge.edge_id for edge in snapshot.edges}
    model, manual, blocked = {}, {}, []
    for item in record["overrides"] if record else []:
        edge_id = int(item["edge_id"])
        if edge_id not in known:
            raise RiskContextMismatch("Scenario edge outside snapshot")
        if item["blocked"]:
            blocked.append(edge_id)
        if item["risk_override"] is not None:
            manual[edge_id] = item["risk_override"]
    if manual and (payload.risk_context is None or payload.data_pack != "dev-mini"):
        raise ValueError("Manual risk requires supported risk_context")
    context = payload.risk_context
    prediction, fingerprint = None, None
    risk_version = routing.RISK_VERSIONS.get(payload.data_pack, "graph-base-risk-v1")
    if context:
        prediction = request.app.state.risk_service.predict(
            data_pack=payload.data_pack,
            graph_version=snapshot.graph_version,
            hazard_id=context.hazard_id,
            impact_version=context.impact_version,
            model_version=context.model_version,
        )
        prediction = prediction.model_copy(deep=True)
        if prediction.predicted_at.utcoffset() is None:
            raise RiskContextMismatch("Prediction timestamp must include a timezone")
        if (
            prediction.data_pack,
            prediction.graph_version,
            prediction.hazard_id,
            prediction.impact_version,
        ) != (payload.data_pack, snapshot.graph_version, context.hazard_id, context.impact_version):
            raise RiskContextMismatch("Prediction context mismatch")
        if context.model_version is not None and prediction.model_version != context.model_version:
            raise RiskContextMismatch("Requested model differs from actual prediction")
        for item in prediction.edge_risks:
            edge_id = int(item.edge_id)
            if edge_id not in known or edge_id in model:
                raise ValueError("Unknown or duplicate prediction edge ID")
            model[edge_id] = item.probability
        captured = prediction.model_dump(mode="json")
        captured["edge_risks"] = sorted(captured["edge_risks"], key=lambda x: int(x["edge_id"]))
        fingerprint = hashlib.sha256(
            json.dumps(captured, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
        ).hexdigest()
        risk_version = prediction.model_version
    if entry.graph is None:
        entry.graph = routing._build_router_graph(snapshot)
    method = getattr(entry.graph, "compare_diagnostics", None)
    if not callable(method):
        raise routing.RouterBindingUnavailable("Native diagnostics boundary is unavailable")
    model_ids, manual_ids = sorted(model), sorted(manual)
    result = method(
        source,
        targets,
        model_ids,
        [model[i] for i in model_ids],
        manual_ids,
        [manual[i] for i in manual_ids],
        blocked,
        context.risk_lambda if context else 0,
    )
    return DiagnosticResponse(
        context=DiagnosticContext(
            calculation_id=uuid4(),
            data_pack=payload.data_pack,
            graph_version=snapshot.graph_version,
            network_release_id=snapshot.network_release_id,
            scenario_id=UUID(record["id"]) if record else None,
            model_version=risk_version,
            risk_lambda=context.risk_lambda if context else 0,
            batch_fingerprint=fingerprint,
            predicted_at=prediction.predicted_at if prediction else None,
            feature_schema_version=prediction.feature_schema_version if prediction else None,
            hazard_id=context.hazard_id if context else None,
            impact_version=context.impact_version if context else None,
            request=payload,
            lineage_status="incomplete" if context else "base-only",
        ),
        baseline=_branch(snapshot, result["baseline"], risk_version, bool(context)),
        scenario=_branch(snapshot, result["scenario"], risk_version, bool(context))
        if record
        else None,
    )


@router.post("/compare-diagnostics", response_model=DiagnosticResponse)
def compare_diagnostics(
    payload: DiagnosticRequest,
    request: Request,
    response: Response,
    expected: Annotated[dict | None, Depends(routing_preconditions)] = None,
):
    try:
        result = calculate(payload, request, expected_identity=expected)
        if result.context.scenario_id:
            scenario = result.scenario
            result_id = scenario_store.save_result(
                str(result.context.scenario_id),
                scenario.status,
                result.context.graph_version,
                result.context.model_version,
                payload.model_dump(mode="json"),
                result.model_dump(mode="json"),
            )
            response.headers["X-Scenario-Result-ID"] = result_id
        return result
    except (routing.UnknownDataPack, RiskEntityNotFound, routing.RouteNotFound) as exc:
        raise HTTPException(404, str(exc)) from exc
    except RiskContextMismatch as exc:
        raise HTTPException(409, str(exc)) from exc
    except (
        routing.RouterBindingUnavailable,
        RiskServiceUnavailable,
        db.DatabaseUnavailable,
    ) as exc:
        raise HTTPException(503, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc

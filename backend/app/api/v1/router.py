"""Week 1 API routes backed by PostgreSQL when configured, fixtures otherwise."""

from __future__ import annotations

import logging
import os
import re
import secrets
from collections.abc import Callable
from datetime import date, datetime
from typing import Annotated, TypeVar

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response, status

from backend.app import db
from backend.app.fixtures import load_example
from backend.app.hazards import filter_hazards, find_hazard_detail, to_hazard_list_items
from backend.app.routing import (
    RouteNotFound,
    RouterBindingUnavailable,
    UnknownDataPack,
    compare_shortest_route,
)
from backend.app.routing_preconditions import routing_preconditions
from backend.app.schemas import (
    ApiErrorEnvelope,
    DataPackResponse,
    DemoStateRequest,
    DemoStateWriteResponse,
    FreightExposureResponse,
    FreightSummaryResponse,
    HazardDetailResponse,
    HazardExposureResponse,
    HazardListItem,
    ImpactSummary,
    RegionResponse,
    RiskExplanationResponse,
    RiskPredictionResponse,
    RiskPredictRequest,
    RiskPredictResponse,
    RoadFeatureCollection,
    RouteCompareRequest,
    RouteComparisonResponse,
)
from etl.data_packs import catalog_rows
from ml.inference.service import (
    RiskContextMismatch,
    RiskEntityNotFound,
    RiskServiceUnavailable,
)

ERROR_RESPONSES = {
    403: {"model": ApiErrorEnvelope, "description": "Browser origin not allowed"},
    404: {"model": ApiErrorEnvelope, "description": "Resource not found"},
    409: {"model": ApiErrorEnvelope, "description": "Version or context conflict"},
    422: {"model": ApiErrorEnvelope, "description": "Invalid request"},
    500: {"model": ApiErrorEnvelope, "description": "Internal server error"},
    503: {"model": ApiErrorEnvelope, "description": "Required service unavailable"},
}
router = APIRouter(prefix="/api/v1", responses=ERROR_RESPONSES)
logger = logging.getLogger(__name__)
T = TypeVar("T")


def try_database(call: Callable[[], T]) -> T | None:
    if not db.is_configured():
        return None
    try:
        return call()
    except Exception:
        logger.exception("Configured database read failed")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database is unavailable",
        ) from None


def require_admin_token(x_admin_token: str | None) -> None:
    expected = os.getenv("ADMIN_TOKEN")
    if not expected:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="ADMIN_TOKEN is not configured",
        )
    # Header values may contain non-ASCII bytes; str comparison raises TypeError.
    if x_admin_token is None or not secrets.compare_digest(
        x_admin_token.encode("utf-8"), expected.encode("utf-8")
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid admin token",
        )


@router.get("/db/status")
def database_status() -> dict[str, object]:
    return db.status()


@router.put("/demo-state", response_model=DemoStateWriteResponse)
def replace_demo_state(
    payload: DemoStateRequest,
    x_admin_token: str | None = Header(default=None, alias="X-Admin-Token"),
) -> DemoStateWriteResponse:
    require_admin_token(x_admin_token)
    if not db.is_configured():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="DATABASE_URL is not configured",
        )

    result = try_database(lambda: db.replace_demo_state(payload.model_dump(mode="json")))
    if result is None:  # pragma: no cover - guarded by is_configured above
        raise HTTPException(status_code=503, detail="Database is unavailable")
    return DemoStateWriteResponse(status="ok", **result)


@router.get("/demo-state", response_model=DemoStateRequest)
def get_demo_state() -> DemoStateRequest:
    row = try_database(db.demo_state)
    if row is not None:
        return DemoStateRequest.model_validate(row)
    if db.is_configured():
        raise HTTPException(status_code=503, detail="Database demo state is incomplete")
    return DemoStateRequest.model_validate(load_example("demo-state.json"))


@router.get("/data-packs", response_model=list[DataPackResponse])
def list_data_packs(request: Request) -> list[DataPackResponse]:
    rows = try_database(db.list_data_packs)
    return [
        DataPackResponse.model_validate(item)
        for item in catalog_rows(request.app.state.router_registry, rows)
    ]


@router.get("/regions", response_model=list[RegionResponse])
def list_regions() -> list[RegionResponse]:
    return [RegionResponse.model_validate(item) for item in load_example("regions.json")]


@router.get("/freight/summary", response_model=FreightSummaryResponse)
def freight_summary() -> FreightSummaryResponse:
    row = try_database(db.freight_summary)
    if row is not None:
        return FreightSummaryResponse.model_validate(row)
    if db.is_configured():
        raise HTTPException(status_code=503, detail="Database freight summary is unavailable")
    return FreightSummaryResponse.model_validate(load_example("freight-summary.json"))


@router.get("/hazards", response_model=list[HazardListItem])
def list_hazards(
    bbox: str | None = Query(
        default=None,
        description="min_lon,min_lat,max_lon,max_lat",
    ),
    time_from: datetime | None = None,
    time_to: datetime | None = None,
    hazard_type: str | None = Query(default=None, alias="type"),
) -> list[HazardListItem]:
    rows = try_database(db.list_hazards)
    hazards = rows if rows is not None else load_example("hazards.json")
    try:
        return to_hazard_list_items(
            filter_hazards(
                hazards,
                bbox=bbox,
                hazard_type=hazard_type,
                time_from=time_from,
                time_to=time_to,
            )
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc


@router.get("/hazards/{hazard_id}", response_model=HazardDetailResponse)
def hazard_detail(hazard_id: str) -> HazardDetailResponse:
    row = try_database(lambda: db.hazard_detail(hazard_id))
    if row is not None:
        return HazardDetailResponse.model_validate(row)
    if db.is_configured():
        raise HTTPException(status_code=404, detail=f"Unknown hazard: {hazard_id}")
    demo_hazard = find_hazard_detail(load_example("demo-state.json")["hazards"], hazard_id)
    if demo_hazard is not None:
        return HazardDetailResponse.model_validate(demo_hazard)
    fixture = HazardDetailResponse.model_validate(load_example("hazard-detail.json"))
    return fixture.model_copy(update={"id": hazard_id})


@router.get("/hazards/{hazard_id}/exposure", response_model=HazardExposureResponse)
def hazard_exposure(hazard_id: str) -> HazardExposureResponse:
    row = try_database(lambda: db.hazard_exposure(hazard_id))
    if row is not None:
        return HazardExposureResponse.model_validate(row)
    if db.is_configured():
        raise HTTPException(status_code=404, detail=f"Unknown hazard exposure: {hazard_id}")
    fixture = HazardExposureResponse.model_validate(load_example("hazard-exposure.json"))
    return fixture.model_copy(update={"hazard_id": hazard_id})


@router.post("/routes/compare", response_model=RouteComparisonResponse)
def compare_routes(
    payload: RouteCompareRequest,
    request: Request,
    response: Response,
    expected: Annotated[dict | None, Depends(routing_preconditions)] = None,
) -> RouteComparisonResponse:
    if payload.scenario_id is not None:
        from backend.app.scenarios import run_scenario_route

        return run_scenario_route(payload, request, response, expected_identity=expected)
    try:
        return compare_shortest_route(
            payload,
            registry=request.app.state.router_registry,
            risk_service=request.app.state.risk_service,
            expected_identity=expected,
        )
    except RouterBindingUnavailable as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except (UnknownDataPack, RiskEntityNotFound, RouteNotFound) as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except RiskServiceUnavailable as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except RiskContextMismatch as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc


@router.get("/roads", response_model=RoadFeatureCollection)
def roads(data_pack: str, request: Request) -> Response:
    try:
        return request.app.state.road_responses.response(
            data_pack,
            ",".join(request.headers.getlist("accept-encoding")),
            registry=request.app.state.router_registry,
        )
    except UnknownDataPack as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc


@router.get("/risk/prediction", response_model=RiskPredictionResponse)
def risk_prediction() -> RiskPredictionResponse:
    row = try_database(db.risk_prediction)
    if row is not None:
        return RiskPredictionResponse.model_validate(row)
    if db.is_configured():
        raise HTTPException(status_code=404, detail="Risk prediction is unavailable")
    return RiskPredictionResponse.model_validate(load_example("risk-prediction.json"))


@router.get("/impacts", response_model=list[ImpactSummary])
def impacts(limit: int = Query(default=100, ge=1, le=200)):
    if not db.is_configured():
        raise HTTPException(status_code=503, detail="Database is not configured")
    try:
        return db.list_impacts(limit)
    except Exception:
        logger.exception("Impact summaries could not be read")
        raise HTTPException(status_code=503, detail="Impact results unavailable") from None


@router.post("/risk/predict", response_model=RiskPredictResponse)
def predict_risk(payload: RiskPredictRequest, request: Request) -> RiskPredictResponse:
    try:
        if payload.data_pack == "eu-nl-de-be-2024":
            raise RiskServiceUnavailable(
                "EU risk inference is unavailable: no validated EU feature calculation or model"
            )
        entry = request.app.state.router_registry.entry_for(payload.data_pack)
        prediction = request.app.state.risk_service.predict(
            data_pack=payload.data_pack,
            hazard_id=payload.hazard_id,
            graph_version=entry.snapshot.graph_version,
            impact_version=payload.impact_version,
            model_version=payload.model_version,
        )
        return RiskPredictResponse.model_validate(prediction.model_dump(mode="json"))
    except (UnknownDataPack, RiskEntityNotFound) as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except RiskServiceUnavailable as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except RiskContextMismatch as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@router.get(
    "/risk/explanations/{batch_fingerprint}/{edge_id}",
    response_model=RiskExplanationResponse,
)
def risk_explanation(
    batch_fingerprint: str, edge_id: str, request: Request
) -> RiskExplanationResponse:
    if (
        not re.fullmatch(r"[0-9a-f]{64}", batch_fingerprint)
        or len(edge_id.removeprefix("-")) > 19
        or not re.fullmatch(r"(?:0|-[1-9][0-9]*|[1-9][0-9]*)", edge_id)
        or not -(2**63) <= int(edge_id) <= 2**63 - 1
    ):
        raise HTTPException(status_code=422, detail="Invalid batch fingerprint or edge ID")
    service = request.app.state.risk_service
    try:
        record = service.explain(batch_fingerprint, edge_id)
    except RiskServiceUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    if record is None:
        raise HTTPException(status_code=404, detail="Prediction explanation not found")
    return RiskExplanationResponse.model_validate(record)


@router.get("/exposure/options")
def exposure_options():
    if not db.is_configured():
        raise HTTPException(status_code=503, detail="Database is not configured")
    try:
        return db.exposure_options()
    except Exception:
        logger.exception("Exposure options unavailable")
        raise HTTPException(status_code=503, detail="Exposure options unavailable") from None


@router.get("/exposure", response_model=FreightExposureResponse)
def freight_exposure(
    period_start: date,
    period_end: date,
    run_id: int = Query(ge=1, le=9223372036854775807),
    freight_release_id: int = Query(ge=1, le=9223372036854775807),
    assignment_version: str = Query(min_length=1, max_length=200),
):
    if period_end <= period_start or not assignment_version.strip():
        raise HTTPException(status_code=422, detail="Invalid period or assignment version")
    if not db.is_configured():
        raise HTTPException(status_code=503, detail="Database is not configured")
    try:
        return FreightExposureResponse.model_validate(
            db.route_freight_exposure(
                run_id, freight_release_id, assignment_version, period_start, period_end
            )
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception:
        logger.exception("Freight exposure unavailable")
        raise HTTPException(status_code=503, detail="Freight exposure unavailable") from None

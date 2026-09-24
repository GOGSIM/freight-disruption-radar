"""Week 1 fixture-backed API routes."""

from __future__ import annotations

from fastapi import APIRouter

from backend.app.fixtures import load_example
from backend.app.schemas import (
    DataPackResponse,
    FreightSummaryResponse,
    HazardDetailResponse,
    HazardExposureResponse,
    HazardListItem,
    RegionResponse,
    RiskPredictionResponse,
    RouteCompareRequest,
    RouteComparisonResponse,
)


router = APIRouter(prefix="/api/v1")


@router.get("/data-packs", response_model=list[DataPackResponse])
def list_data_packs() -> list[DataPackResponse]:
    return [DataPackResponse.model_validate(item) for item in load_example("data-packs.json")]


@router.get("/regions", response_model=list[RegionResponse])
def list_regions() -> list[RegionResponse]:
    return [RegionResponse.model_validate(item) for item in load_example("regions.json")]


@router.get("/freight/summary", response_model=FreightSummaryResponse)
def freight_summary() -> FreightSummaryResponse:
    return FreightSummaryResponse.model_validate(load_example("freight-summary.json"))


@router.get("/hazards", response_model=list[HazardListItem])
def list_hazards() -> list[HazardListItem]:
    return [HazardListItem.model_validate(item) for item in load_example("hazards.json")]


@router.get("/hazards/{hazard_id}", response_model=HazardDetailResponse)
def hazard_detail(hazard_id: str) -> HazardDetailResponse:
    fixture = HazardDetailResponse.model_validate(load_example("hazard-detail.json"))
    return fixture.model_copy(update={"id": hazard_id})


@router.get("/hazards/{hazard_id}/exposure", response_model=HazardExposureResponse)
def hazard_exposure(hazard_id: str) -> HazardExposureResponse:
    fixture = HazardExposureResponse.model_validate(load_example("hazard-exposure.json"))
    return fixture.model_copy(update={"hazard_id": hazard_id})


@router.post("/routes/compare", response_model=RouteComparisonResponse)
def compare_routes(_: RouteCompareRequest) -> RouteComparisonResponse:
    return RouteComparisonResponse.model_validate(load_example("route-comparison.json"))


@router.get("/risk/prediction", response_model=RiskPredictionResponse)
def risk_prediction() -> RiskPredictionResponse:
    return RiskPredictionResponse.model_validate(load_example("risk-prediction.json"))


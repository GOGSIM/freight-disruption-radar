"""Pydantic contract models for Week 1 mock API fixtures."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class HealthLiveResponse(BaseModel):
    status: Literal["ok"]


class ApiError(BaseModel):
    code: str
    message: str
    details: dict[str, Any] = Field(default_factory=dict)
    request_id: str


class ApiErrorEnvelope(BaseModel):
    error: ApiError


class DataPackResponse(BaseModel):
    id: str
    name: str
    status: Literal["ready", "planned"]
    graph_version: str | None = None


class RegionResponse(BaseModel):
    id: str
    name: str
    country_code: str


class FreightSummaryCommodity(BaseModel):
    code: str
    name: str
    tonnage: float


class FreightSummaryResponse(BaseModel):
    data_pack: str
    total_tonnage: float
    total_value_usd: float
    flow_count: int
    top_commodities: list[FreightSummaryCommodity]


class HazardListItem(BaseModel):
    id: str
    type: str
    severity: float = Field(ge=0.0, le=1.0)
    start_at: datetime
    end_at: datetime | None = None
    geometry: dict[str, Any]


class HazardDetailResponse(BaseModel):
    id: str
    type: str
    severity: float = Field(ge=0.0, le=1.0)
    source: str
    geometry_method: str
    confidence: float = Field(ge=0.0, le=1.0)
    start_at: datetime
    end_at: datetime | None = None


class HazardExposureCommodity(BaseModel):
    code: str
    tonnage: float


class HazardExposureResponse(BaseModel):
    hazard_id: str
    affected_edge_ids: list[int]
    affected_edge_count: int
    exposed_tonnage: float
    exposed_value_usd: float
    commodities: list[HazardExposureCommodity]


class RiskFactorContribution(BaseModel):
    feature: str
    contribution: float


class RiskPredictionResponse(BaseModel):
    entity_type: str
    entity_id: int
    probability: float = Field(ge=0.0, le=1.0)
    model_version: str
    predicted_at: datetime
    top_factors: list[RiskFactorContribution]


class RouteVariant(BaseModel):
    edge_ids: list[int]
    distance_m: float
    weighted_risk: float = Field(ge=0.0, le=1.0)
    max_edge_risk: float = Field(ge=0.0, le=1.0)
    geometry: dict[str, Any]


class RouteComparisonResponse(BaseModel):
    shortest: RouteVariant
    safest: RouteVariant
    graph_version: str
    risk_version: str


class RouteCompareRequest(BaseModel):
    """Minimal request shell for the Week 1 mock route comparison endpoint."""

    model_config = ConfigDict(extra="allow")

    data_pack: str = "dev-mini"


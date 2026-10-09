"""Pydantic contract models for Week 1 mock API fixtures."""

from __future__ import annotations

import math
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


INT64_MIN = -(2**63)
INT64_MAX = (2**63) - 1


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
    model_config = ConfigDict(allow_inf_nan=False)

    status: Literal["ok", "unavailable"] = "ok"
    edge_ids: list[str] = Field(default_factory=list)
    distance_m: float | None = Field(default=None, ge=0.0)
    weighted_risk: float | None = Field(default=None, ge=0.0, le=1.0)
    max_edge_risk: float | None = Field(default=None, ge=0.0, le=1.0)
    geometry: dict[str, Any] | None = None
    reason: str | None = None

    @field_validator("edge_ids")
    @classmethod
    def validate_edge_ids(cls, values: list[str]) -> list[str]:
        for value in values:
            try:
                parsed = int(value)
            except ValueError as exc:
                raise ValueError("edge IDs must be canonical signed int64 strings") from exc
            if str(parsed) != value or parsed < INT64_MIN or parsed > INT64_MAX:
                raise ValueError("edge IDs must be canonical signed int64 strings")
        return values

    @field_validator("geometry")
    @classmethod
    def validate_geometry(cls, value: dict[str, Any] | None) -> dict[str, Any] | None:
        if value is None:
            return value
        if value.get("type") != "LineString":
            raise ValueError("route geometry must be a GeoJSON LineString")
        coordinates = value.get("coordinates")
        if not isinstance(coordinates, list):
            raise ValueError("route geometry coordinates must be a list")
        for coordinate in coordinates:
            if not isinstance(coordinate, (list, tuple)) or len(coordinate) < 2:
                raise ValueError("route geometry coordinates must contain longitude and latitude")
            longitude, latitude = coordinate[:2]
            if (
                isinstance(longitude, bool)
                or isinstance(latitude, bool)
                or not isinstance(longitude, (int, float))
                or not isinstance(latitude, (int, float))
                or not math.isfinite(longitude)
                or not math.isfinite(latitude)
                or longitude < -180.0
                or longitude > 180.0
                or latitude < -90.0
                or latitude > 90.0
            ):
                raise ValueError("route geometry coordinates must be finite and within bounds")
        return value

    @model_validator(mode="after")
    def validate_status_payload(self) -> "RouteVariant":
        metrics = (self.distance_m, self.weighted_risk, self.max_edge_risk)
        if self.status == "unavailable":
            if self.edge_ids or any(value is not None for value in metrics) or self.geometry is not None:
                raise ValueError("unavailable route variants must not contain route data")
            if self.reason is None or not self.reason.strip():
                raise ValueError("unavailable route variants require a reason")
            return self
        if any(value is None for value in metrics):
            raise ValueError("available route variants require distance and risk metrics")
        if self.reason is not None:
            raise ValueError("available route variants must not contain an unavailable reason")
        if self.weighted_risk > self.max_edge_risk:
            raise ValueError("weighted route risk cannot exceed maximum edge risk")
        if self.distance_m == 0.0:
            if self.edge_ids:
                raise ValueError("zero-length routes must not contain edges")
            if self.weighted_risk != 0.0 or self.max_edge_risk != 0.0:
                raise ValueError("zero-length routes must have zero risk metrics")
            return self
        if not self.edge_ids:
            raise ValueError("positive-length routes require at least one edge")
        if self.geometry is None or len(self.geometry["coordinates"]) < 2:
            raise ValueError("positive-length routes require a LineString with at least two points")
        return self


class RouteComparisonResponse(BaseModel):
    shortest: RouteVariant
    safest: RouteVariant
    graph_version: str
    risk_version: str

    @field_validator("graph_version", "risk_version")
    @classmethod
    def require_version_content(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("route versions must not be blank")
        return value

    @model_validator(mode="after")
    def require_shortest_route(self) -> "RouteComparisonResponse":
        if self.shortest.status != "ok":
            raise ValueError("shortest route must be available")
        return self


class Coordinate(BaseModel):
    lat: float = Field(ge=-90.0, le=90.0)
    lon: float = Field(ge=-180.0, le=180.0)


class RouteCompareRequest(BaseModel):
    """Week 4 route comparison request.

    Endpoints may be explicit road node IDs or coordinates resolved to the
    nearest road node in the selected graph snapshot.
    """

    model_config = ConfigDict(extra="allow")

    data_pack: str = "dev-mini"
    origin_node_id: int | None = None
    destination_node_id: int | None = None
    origin: Coordinate | None = None
    destination: Coordinate | None = None

    @model_validator(mode="after")
    def require_one_endpoint_mode_per_side(self) -> "RouteCompareRequest":
        origin_modes = int(self.origin_node_id is not None) + int(self.origin is not None)
        destination_modes = int(self.destination_node_id is not None) + int(
            self.destination is not None
        )
        if origin_modes != 1:
            raise ValueError("origin must be provided as exactly one of origin_node_id or origin")
        if destination_modes != 1:
            raise ValueError(
                "destination must be provided as exactly one of destination_node_id or destination"
            )
        return self


class DemoHazardInput(BaseModel):
    id: str
    type: str
    severity: float = Field(ge=0.0, le=1.0)
    start_at: datetime
    end_at: datetime | None = None
    geometry: dict[str, Any]
    source: str = "api"
    geometry_method: str = "geojson"
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)


class DemoStateRequest(BaseModel):
    data_packs: list[DataPackResponse]
    freight_summary: FreightSummaryResponse
    hazards: list[DemoHazardInput]
    hazard_exposures: list[HazardExposureResponse] = Field(default_factory=list)
    risk_prediction: RiskPredictionResponse
    route_comparison: RouteComparisonResponse


class DemoStateWriteResponse(BaseModel):
    status: Literal["ok"]
    data_pack_count: int
    hazard_count: int

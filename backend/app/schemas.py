"""Pydantic contract models for Week 1 mock API fixtures."""

from __future__ import annotations

import math
import re
from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

INT64_MIN = -(2**63)
INT64_MAX = 2**63 - 1
CANONICAL_INT64 = re.compile(r"(?:0|[1-9][0-9]*|-[1-9][0-9]*)")


def _is_canonical_int64_string(value: object) -> bool:
    if not isinstance(value, str) or CANONICAL_INT64.fullmatch(value) is None:
        return False
    try:
        parsed = int(value)
    except ValueError:
        return False
    return INT64_MIN <= parsed <= INT64_MAX


class HealthLiveResponse(BaseModel):
    status: Literal["ok"]


class ApiError(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str
    message: str
    details: dict[str, Any] = Field(default_factory=dict)
    request_id: str


class ApiErrorEnvelope(BaseModel):
    model_config = ConfigDict(extra="forbid")

    error: ApiError


class DataPackResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    name: str
    status: Literal["ready", "planned"]
    graph_version: str | None = None


class RegionResponse(BaseModel):
    id: str
    name: str
    country_code: str


class FreightSummaryCommodity(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str
    name: str
    tonnage: float


class FreightSummaryResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    data_pack: str
    total_tonnage: float
    total_value_usd: float
    flow_count: int
    top_commodities: list[FreightSummaryCommodity]


class HazardListItem(BaseModel):
    id: str
    type: str
    severity: float | None = Field(ge=0.0, le=1.0)
    start_at: datetime
    end_at: datetime | None = None
    geometry: dict[str, Any]


class HazardDetailResponse(BaseModel):
    id: str
    type: str
    severity: float | None = Field(ge=0.0, le=1.0)
    source: str
    geometry_method: str
    confidence: float = Field(ge=0.0, le=1.0)
    start_at: datetime
    end_at: datetime | None = None


class HazardExposureCommodity(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str
    tonnage: float


class HazardExposureResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    hazard_id: str
    affected_edge_ids: list[str]
    affected_edge_count: int
    exposed_tonnage: float
    exposed_value_usd: float
    commodities: list[HazardExposureCommodity]

    @field_validator("affected_edge_ids", mode="before")
    @classmethod
    def serialize_edge_ids(cls, value: object) -> object:
        if isinstance(value, list):
            return [str(item) for item in value]
        return value


class RiskFactorContribution(BaseModel):
    model_config = ConfigDict(extra="forbid")

    feature: str
    contribution: float


class RiskPredictionResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    entity_type: str
    entity_id: int
    probability: float = Field(ge=0.0, le=1.0)
    model_version: str
    predicted_at: datetime
    top_factors: list[RiskFactorContribution]


class RiskPredictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    data_pack: str = Field(min_length=1)
    hazard_id: str = Field(min_length=1)
    impact_version: str = Field(min_length=1)
    model_version: str | None = None


class EdgeRiskPredictionResponse(BaseModel):
    edge_id: str
    probability: float = Field(ge=0.0, le=1.0, allow_inf_nan=False)

    @field_validator("edge_id")
    @classmethod
    def validate_edge_id(cls, value: str) -> str:
        if not re.fullmatch(r"(?:0|-[1-9][0-9]*|[1-9][0-9]*)", value):
            raise ValueError("edge_id must be a canonical signed decimal string")
        if not -(2**63) <= int(value) <= 2**63 - 1:
            raise ValueError("edge_id exceeds signed 64-bit range")
        return value


class RiskPredictResponse(BaseModel):
    hazard_id: str
    data_pack: str
    graph_version: str
    impact_version: str
    feature_schema_version: str
    model_version: str
    predicted_at: datetime
    edge_risks: list[EdgeRiskPredictionResponse]


class RiskExplanationFactor(BaseModel):
    model_config = ConfigDict(extra="forbid")

    feature: str
    feature_value: float = Field(allow_inf_nan=False)
    contribution: float = Field(allow_inf_nan=False)


class RiskExplanationResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    batch_fingerprint: str
    edge_id: str
    data_pack: str
    graph_version: str
    network_release_id: int
    hazard_id: str
    impact_version: str
    feature_schema_version: str
    model_version: str
    calibration_version: str | None
    predicted_at: datetime
    feature_cutoff_at: datetime
    source_release_ids: list[int]
    probability: float = Field(ge=0, le=1, allow_inf_nan=False)
    method: str
    output_scale: Literal["raw-margin", "log-odds", "probability"]
    base_value: float = Field(allow_inf_nan=False)
    top_features: list[RiskExplanationFactor]


class LineStringGeometry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["LineString"]
    coordinates: list[tuple[float, float]]

    @model_validator(mode="after")
    def validate_positions(self) -> LineStringGeometry:
        if len(self.coordinates) < 2:
            raise ValueError("LineString geometry requires at least two positions")
        for lon, lat in self.coordinates:
            if not (math.isfinite(lon) and math.isfinite(lat)):
                raise ValueError("LineString coordinates must be finite")
            if not (-180 <= lon <= 180 and -90 <= lat <= 90):
                raise ValueError("LineString coordinates must be WGS84 longitude/latitude")
        return self


class RouteVariant(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["ok", "unavailable"] = "ok"
    edge_ids: list[str] = Field(default_factory=list)
    distance_m: float | None = None
    weighted_risk: float | None = Field(default=None, ge=0.0, le=1.0)
    max_edge_risk: float | None = Field(default=None, ge=0.0, le=1.0)
    geometry: LineStringGeometry | None = None
    reason: str | None = None

    @model_validator(mode="after")
    def validate_status_contract(self) -> RouteVariant:
        if any(not _is_canonical_int64_string(value) for value in self.edge_ids):
            raise ValueError("route edge IDs must be canonical signed 64-bit decimal strings")
        if self.status == "unavailable":
            if self.edge_ids or any(
                value is not None
                for value in (
                    self.distance_m,
                    self.weighted_risk,
                    self.max_edge_risk,
                    self.geometry,
                )
            ):
                raise ValueError("unavailable route must not contain metrics, edges, or geometry")
            if not self.reason:
                raise ValueError("unavailable route requires a reason")
            return self
        if self.distance_m is None or not math.isfinite(self.distance_m) or self.distance_m < 0:
            raise ValueError("available route requires a finite non-negative distance")
        if self.weighted_risk is None or self.max_edge_risk is None:
            raise ValueError("available route requires risk metrics")
        if self.distance_m == 0:
            if (
                self.edge_ids
                or self.weighted_risk != 0
                or self.max_edge_risk != 0
                or self.geometry is not None
            ):
                raise ValueError(
                    "zero-length route requires no edges, zero risk metrics, and null geometry"
                )
            return self
        if not self.edge_ids:
            raise ValueError("positive-length route requires at least one edge")
        if self.geometry is None:
            raise ValueError("non-empty route requires geometry")
        return self


class RouteComparisonResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    shortest: RouteVariant
    safest: RouteVariant
    graph_version: str
    risk_version: str


class Coordinate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    lat: float = Field(ge=-90.0, le=90.0, allow_inf_nan=False)
    lon: float = Field(ge=-180.0, le=180.0, allow_inf_nan=False)

    @field_validator("lat", "lon", mode="before")
    @classmethod
    def json_number(cls, value):
        if type(value) not in (int, float):
            raise ValueError("Coordinate must be a JSON number")
        return value


class RiskRouteContext(BaseModel):
    model_config = ConfigDict(extra="forbid")

    hazard_id: str = Field(min_length=1)
    impact_version: str = Field(min_length=1)
    model_version: str | None = None
    risk_lambda: float = Field(default=2.0, ge=0.0, allow_inf_nan=False)


class RouteCompareRequest(BaseModel):
    """Week 4 route comparison request.

    Endpoints may be explicit road node IDs or coordinates resolved to the
    nearest road node in the selected graph snapshot.
    """

    model_config = ConfigDict(extra="forbid")

    data_pack: str = "dev-mini"
    origin_node_id: str | None = None
    destination_node_id: str | None = None
    origin: Coordinate | None = None
    destination: Coordinate | None = None
    risk_context: RiskRouteContext | None = None
    scenario_id: str | None = Field(default=None, min_length=1)

    @model_validator(mode="after")
    def require_one_endpoint_mode_per_side(self) -> RouteCompareRequest:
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
        for name, value in (
            ("origin_node_id", self.origin_node_id),
            ("destination_node_id", self.destination_node_id),
        ):
            if value is not None and not _is_canonical_int64_string(value):
                raise ValueError(f"{name} must be a canonical signed 64-bit decimal string")
        return self


class RoadFeatureProperties(BaseModel):
    edge_id: str
    osm_way_id: str | None = None
    road_class: str

    @field_validator("edge_id")
    @classmethod
    def validate_edge_id(cls, value: str) -> str:
        if not _is_canonical_int64_string(value):
            raise ValueError("road edge ID must be a canonical signed 64-bit decimal string")
        return value


class RoadFeature(BaseModel):
    type: Literal["Feature"] = "Feature"
    properties: RoadFeatureProperties
    geometry: LineStringGeometry


class RoadFeatureCollection(BaseModel):
    type: Literal["FeatureCollection"] = "FeatureCollection"
    graph_version: str
    features: list[RoadFeature]


class DemoHazardInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    type: str
    severity: float | None = Field(ge=0.0, le=1.0)
    start_at: datetime
    end_at: datetime | None = None
    geometry: dict[str, Any]
    source: str = "api"
    geometry_method: str = "geojson"
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)


class DemoStateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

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


class ImpactSummary(BaseModel):
    run_id: str
    event: str
    hazard_id: str
    network_release_id: str
    graph_version: str
    impact_version: str
    method: Literal["intersects", "dwithin"]
    buffer_m: float = Field(ge=0, allow_inf_nan=False)
    computed_at: datetime
    provenance_kind: Literal["external", "synthetic"]
    affected_edges: int = Field(ge=0)
    length_m: float = Field(ge=0, allow_inf_nan=False)


class ExposureCommodity(BaseModel):
    commodity_id: str = Field(pattern=r"^[1-9][0-9]*$")
    commodity: str = Field(min_length=1)
    total_flows: int = Field(ge=0)
    assigned_flows: int = Field(ge=0)
    exposed_flows: int = Field(ge=0)
    total_tonnage: float = Field(ge=0, allow_inf_nan=False)
    exposed_tonnage: float = Field(ge=0, allow_inf_nan=False)

    @model_validator(mode="after")
    def check_totals(self):
        if not self.exposed_flows <= self.assigned_flows <= self.total_flows:
            raise ValueError("Inconsistent exposure counts")
        if self.exposed_tonnage > self.total_tonnage:
            raise ValueError("Exposure exceeds total tonnage")
        return self


class FreightExposureResponse(BaseModel):
    run_id: str
    freight_release_id: str
    assignment_version: str
    period_start: date
    period_end: date
    temporal_overlap: bool
    commodities: list[ExposureCommodity]

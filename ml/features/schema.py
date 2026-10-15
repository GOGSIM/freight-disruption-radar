"""Typed feature rows shared by training and online inference."""

from __future__ import annotations

import math
import re
from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

FeatureSchemaVersion = Literal["risk-features-v0", "risk-features-v1"]

CATEGORICAL_FEATURES = ("hazard_type", "impact_method", "road_class")
NUMERIC_FEATURES_V0 = (
    "hazard_severity",
    "geometry_confidence",
    "buffer_m",
    "edge_length_m",
    "event_month",
)
NUMERIC_FEATURES_V1 = NUMERIC_FEATURES_V0 + (
    "baseline_tonnage",
    "baseline_value_usd",
    "commodity_count",
)


def predictor_names(version: FeatureSchemaVersion) -> tuple[str, ...]:
    numeric = NUMERIC_FEATURES_V0 if version == "risk-features-v0" else NUMERIC_FEATURES_V1
    return CATEGORICAL_FEATURES + numeric


def _canonical_int64(value: str, label: str) -> str:
    if not re.fullmatch(r"(?:0|-[1-9][0-9]*|[1-9][0-9]*)", value):
        raise ValueError(f"{label} must be a canonical signed decimal string")
    parsed = int(value)
    if not -(2**63) <= parsed <= 2**63 - 1:
        raise ValueError(f"{label} exceeds signed 64-bit range")
    return value


def _utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        raise ValueError("timestamps must include a timezone")
    return value.astimezone(UTC)


class RiskFeatureVector(BaseModel):
    """Features known at a hazard observation cutoff for one road edge."""

    model_config = ConfigDict(extra="forbid")

    feature_schema_version: FeatureSchemaVersion
    data_pack: str = Field(min_length=1)
    observation_time: datetime
    feature_cutoff_at: datetime
    hazard_id: str = Field(min_length=1)
    edge_id: str
    network_release_id: int
    graph_version: str = Field(min_length=1)
    impact_version: str = Field(min_length=1)
    source_release_ids: list[int] = Field(min_length=1)
    hazard_type: str = Field(min_length=1)
    hazard_severity: float = Field(ge=0.0, le=1.0, allow_inf_nan=False)
    geometry_confidence: float = Field(ge=0.0, le=1.0, allow_inf_nan=False)
    impact_method: str = Field(min_length=1)
    buffer_m: float = Field(ge=0.0, allow_inf_nan=False)
    road_class: str = Field(min_length=1)
    edge_length_m: float = Field(gt=0.0, allow_inf_nan=False)
    event_month: int = Field(ge=1, le=12)
    baseline_tonnage: float | None = Field(default=None, ge=0.0, allow_inf_nan=False)
    baseline_value_usd: float | None = Field(default=None, ge=0.0, allow_inf_nan=False)
    commodity_count: int | None = Field(default=None, ge=0)
    freight_feature_at: datetime | None = None

    @field_validator("edge_id")
    @classmethod
    def validate_edge_id(cls, value: str) -> str:
        return _canonical_int64(value, "edge_id")

    @field_validator("network_release_id", "source_release_ids")
    @classmethod
    def validate_release_ids(cls, value: int | list[int]) -> int | list[int]:
        values = value if isinstance(value, list) else [value]
        if any(not -(2**63) <= item <= 2**63 - 1 for item in values):
            raise ValueError("release ID exceeds signed 64-bit range")
        return value

    @field_validator("observation_time", "feature_cutoff_at", "freight_feature_at")
    @classmethod
    def normalize_timestamps(cls, value: datetime | None) -> datetime | None:
        return None if value is None else _utc(value)

    @model_validator(mode="after")
    def validate_cutoff_and_schema(self) -> RiskFeatureVector:
        if self.feature_cutoff_at != self.observation_time:
            raise ValueError("feature_cutoff_at must equal the hazard observation_time")
        if self.freight_feature_at is not None and self.freight_feature_at > self.feature_cutoff_at:
            raise ValueError("freight features must not be newer than the feature cutoff")
        if self.feature_schema_version == "risk-features-v1":
            if self.baseline_tonnage is None or self.commodity_count is None:
                raise ValueError("v1 requires baseline_tonnage and commodity_count")
            if self.freight_feature_at is None:
                raise ValueError("v1 requires freight_feature_at")
        return self

    def predictor_values(self) -> dict[str, str | float | int | None]:
        payload = self.model_dump()
        return {name: payload[name] for name in predictor_names(self.feature_schema_version)}


class FeatureSourceRow(RiskFeatureVector):
    """Normalized source row before the proxy target is derived."""

    target_exposed_tonnage: float = Field(ge=0.0, allow_inf_nan=False)
    target_exposed_value_usd: float = Field(ge=0.0, allow_inf_nan=False)
    target_affected_edge_count: int = Field(ge=0)


class FeatureObservation(RiskFeatureVector):
    """Training observation with auditable target inputs."""

    observation_id: str = Field(min_length=1)
    target_exposed_tonnage: float = Field(ge=0.0, allow_inf_nan=False)
    target_exposed_value_usd: float = Field(ge=0.0, allow_inf_nan=False)
    target_affected_edge_count: int = Field(ge=0)
    high_impact_proxy: bool

    @model_validator(mode="after")
    def validate_target(self) -> FeatureObservation:
        expected = high_impact_proxy(
            exposed_tonnage=self.target_exposed_tonnage,
            exposed_value_usd=self.target_exposed_value_usd,
            hazard_severity=self.hazard_severity,
            affected_edge_count=self.target_affected_edge_count,
        )
        if self.high_impact_proxy is not expected:
            raise ValueError("high_impact_proxy does not match the frozen target rule")
        return self


def high_impact_proxy(
    *,
    exposed_tonnage: float,
    exposed_value_usd: float,
    hazard_severity: float,
    affected_edge_count: int,
) -> bool:
    values = (exposed_tonnage, exposed_value_usd, hazard_severity)
    if not all(math.isfinite(value) for value in values):
        raise ValueError("target inputs must be finite")
    return (
        exposed_tonnage >= 100_000
        or exposed_value_usd >= 200_000_000
        or (hazard_severity >= 0.75 and affected_edge_count >= 2)
    )

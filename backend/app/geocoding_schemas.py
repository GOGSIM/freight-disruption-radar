"""W17 additive HTTP models; existing route/scenario response shapes are unchanged."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from backend.app.schemas import Coordinate, _is_canonical_int64_string


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class CandidateSourceResponse(StrictModel):
    provider: Literal["photon", "demo-catalog"]
    object_id: str
    attribution: str
    attribution_url: str | None


class CandidateResponse(Coordinate):
    id: str = Field(min_length=1, max_length=256)
    label: str = Field(min_length=1, max_length=500)
    source: CandidateSourceResponse
    coverage: Literal["inside", "outside", "unknown"]
    synthetic: bool


class SearchResponse(StrictModel):
    data_pack: str
    query: str
    provider: Literal["photon", "demo-catalog"]
    candidates: list[CandidateResponse] = Field(max_length=5)


class ResolveRequest(StrictModel):
    data_pack: str = Field(min_length=1, max_length=100)
    graph_version: str = Field(min_length=1, max_length=200)
    network_release_id: str
    endpoint_policy_version: str = Field(min_length=1, max_length=200)
    origin: Coordinate
    destination: Coordinate

    @field_validator("data_pack", "graph_version", "endpoint_policy_version")
    @classmethod
    def nonblank(cls, value):
        if not value.strip():
            raise ValueError("Expected a nonblank identifier")
        return value

    @field_validator("network_release_id")
    @classmethod
    def release_id(cls, value):
        if not _is_canonical_int64_string(value) or int(value) <= 0:
            raise ValueError("Expected a positive int64 string")
        return value


class Reason(StrictModel):
    code: str
    message: str


class ResolvedEndpoint(StrictModel):
    valid: bool
    input: Coordinate
    snapped: Coordinate | None
    snap_distance_m: float | None = Field(ge=0, allow_inf_nan=False)
    max_snap_distance_m: float = Field(gt=0, allow_inf_nan=False)
    physical_node_id: str | None
    node_ids: list[str]
    mode: Literal["node", "neutral-origin", "arrival-state-set"]
    reason: Reason | None


class ResolveResponse(StrictModel):
    data_pack: str
    graph_version: str
    network_release_id: str
    endpoint_policy_version: str
    valid: bool
    origin: ResolvedEndpoint
    destination: ResolvedEndpoint


class Capability(StrictModel):
    state: Literal["ready", "unavailable", "unsupported", "unknown"]
    reasons: list[Reason]

    @model_validator(mode="after")
    def reasons_match_state(self):
        if (self.state == "ready") != (not self.reasons):
            raise ValueError("Capability state and reasons disagree")
        return self


class GeocodingCapability(Capability):
    provider: Literal["photon", "demo-catalog"] | None
    mode: Literal["explicit-search"] = "explicit-search"


class ScenarioCapabilities(StrictModel):
    read: Capability
    write: Capability
    blocking: Capability
    manual_risk: Capability


class Capabilities(StrictModel):
    routing: Capability
    analytics: Capability
    ml: Capability
    scenarios: ScenarioCapabilities
    geocoding: GeocodingCapability


class GraphIdentity(StrictModel):
    graph_version: str
    network_release_id: str
    policy_version: str | None


class Coverage(StrictModel):
    bbox: tuple[float, float, float, float]
    kind: Literal["synthetic", "extract", "major-road-corridor"]
    synthetic: bool
    note: str


class EndpointPolicyResponse(StrictModel):
    version: str
    status: Literal["draft", "active"]
    max_snap_distance_m: float = Field(gt=0, allow_inf_nan=False)
    distance_metric: Literal["haversine-to-endpoint"]
    destination_mode: Literal["node", "arrival-state-set"]


class PackCapabilitiesResponse(StrictModel):
    id: str
    ready: bool
    graph: GraphIdentity | None
    coverage: Coverage | None
    endpoint_policy: EndpointPolicyResponse | None
    capabilities: Capabilities

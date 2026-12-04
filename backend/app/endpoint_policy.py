"""Shared, compute-free endpoint validation. No implicit production snap limits."""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, field_validator

from backend.app.geocoding import GeocodingContext
from backend.app.schemas import Coordinate, _is_canonical_int64_string

ROOT = Path(__file__).resolve().parents[2]


class EndpointError(Exception):
    def __init__(self, status: int, reason: str, **details):
        super().__init__(reason)
        self.status = status
        self.details = {"reason_code": reason, **details}


class EndpointPolicy(BaseModel):
    """Trusted operator configuration; values must be agreed outside the application."""

    model_config = ConfigDict(extra="forbid", frozen=True)
    data_pack: str = Field(min_length=1, max_length=100)
    graph_version: str = Field(min_length=1, max_length=200)
    network_release_id: str
    version: str = Field(min_length=1, max_length=200)
    bbox: tuple[float, float, float, float]
    max_snap_distance_m: float = Field(gt=0, allow_inf_nan=False)

    @field_validator("max_snap_distance_m", mode="before")
    @classmethod
    def number(cls, value):
        if type(value) not in (int, float):
            raise ValueError("Expected a JSON number")
        return value

    @field_validator("bbox", mode="before")
    @classmethod
    def numeric_bounds(cls, value):
        if not isinstance(value, (list, tuple)) or any(type(v) not in (int, float) for v in value):
            raise ValueError("Expected numeric coverage bounds")
        return value

    @field_validator("network_release_id")
    @classmethod
    def release_id(cls, value):
        if not _is_canonical_int64_string(value) or int(value) <= 0:
            raise ValueError("Expected a positive int64 string")
        return value

    @field_validator("bbox")
    @classmethod
    def bounds(cls, value):
        a, b, c, d = value
        if not (-180 <= a <= c <= 180 and -90 <= b <= d <= 90):
            raise ValueError("Invalid coverage bounds")
        return value

    @field_validator("data_pack", "graph_version", "version")
    @classmethod
    def nonblank(cls, value):
        if not value.strip():
            raise ValueError("Expected a nonblank identifier")
        return value


def load_policies(raw: str | None) -> dict[str, EndpointPolicy]:
    if not raw:
        return {}
    if len(raw) > 65536:
        raise ValueError("Endpoint policy configuration too large")
    values = json.loads(raw)
    if not isinstance(values, list) or len(values) > 64:
        raise ValueError("Expected a bounded policy list")
    policies = [EndpointPolicy.model_validate(v) for v in values]
    if len({p.data_pack for p in policies}) != len(policies):
        raise ValueError("Duplicate data-pack policy")
    return {p.data_pack: p for p in policies}


def identity(snapshot):
    return {
        "graph_version": snapshot.graph_version,
        "network_release_id": str(snapshot.network_release_id),
    }


def check_identity(snapshot, policy, expected):
    actual = identity(snapshot)
    actual["endpoint_policy_version"] = policy.version if policy else None
    if expected and any(value != actual.get(key) for key, value in expected.items()):
        raise EndpointError(
            409,
            "graph_identity_mismatch",
            data_pack=snapshot.data_pack_id,
            expected=expected,
            actual=actual,
        )


def haversine_m(a, b, c, d):
    phi_a, phi_c = math.radians(a), math.radians(c)
    v = (
        math.sin(math.radians(c - a) / 2) ** 2
        + math.cos(phi_a) * math.cos(phi_c) * math.sin(math.radians(d - b) / 2) ** 2
    )
    v = min(1.0, max(0.0, v))
    return 6_371_000.0 * 2 * math.atan2(math.sqrt(v), math.sqrt(1 - v))


def validate_and_resolve_endpoints(snapshot, request, policy=None, *, expected_identity=None):
    """Return both sides before any caller performs inference, native search or save."""
    coordinates = request.origin is not None or request.destination is not None
    if policy and (
        policy.data_pack != snapshot.data_pack_id
        or policy.graph_version != snapshot.graph_version
        or policy.network_release_id != str(snapshot.network_release_id)
    ):
        if coordinates:
            raise EndpointError(
                409, "endpoint_policy_identity_mismatch", data_pack=snapshot.data_pack_id
            )
        policy = None
    check_identity(snapshot, policy, expected_identity)
    if coordinates and policy is None:
        raise EndpointError(
            503, "endpoint_policy_unavailable", data_pack=snapshot.data_pack_id, retryable=False
        )
    if not snapshot.nodes:
        raise EndpointError(503, "graph_not_loaded", data_pack=snapshot.data_pack_id)
    by_id = {node.node_id: node for node in snapshot.nodes}

    def resolve(coordinate, explicit_id, destination):
        if explicit_id is not None:
            if not _is_canonical_int64_string(explicit_id) or int(explicit_id) not in by_id:
                raise ValueError("Unknown or invalid road node ID")
            node = by_id[int(explicit_id)]
            return {
                "valid": True,
                "input": None,
                "snapped": {"lat": node.lat, "lon": node.lon},
                "snap_distance_m": None,
                "max_snap_distance_m": None,
                "physical_node_id": str(node.node_id),
                "node_ids": [str(node.node_id)],
                "mode": "node",
                "reason": None,
            }
        if coordinate is None:
            raise ValueError("Missing route endpoint")
        coordinate = Coordinate.model_validate(coordinate)
        result = {
            "valid": False,
            "input": coordinate.model_dump(),
            "snapped": None,
            "snap_distance_m": None,
            "max_snap_distance_m": policy.max_snap_distance_m,
            "physical_node_id": None,
            "node_ids": [],
            "mode": ("arrival-state-set" if destination else "neutral-origin")
            if snapshot.coordinate_endpoints
            else "node",
            "reason": None,
        }
        a, b, c, d = policy.bbox
        if not (a <= coordinate.lon <= c and b <= coordinate.lat <= d):
            result["reason"] = {
                "code": "outside_coverage",
                "message": "Point is outside supported coverage",
            }
            return result

        def distance(node):
            return haversine_m(coordinate.lat, coordinate.lon, node.lat, node.lon)

        if snapshot.coordinate_endpoints:
            endpoint = min(
                snapshot.coordinate_endpoints,
                key=lambda e: (distance(e.start_node), e.physical_node_id),
            )
            node, physical = endpoint.start_node, endpoint.physical_node_id
            targets = endpoint.arrival_node_ids if destination else (node.node_id,)
        else:
            node = min(snapshot.nodes, key=lambda n: (distance(n), n.node_id))
            physical, targets = node.node_id, (node.node_id,)
        result.update(
            snapped={"lat": node.lat, "lon": node.lon},
            snap_distance_m=distance(node),
            physical_node_id=str(physical),
        )
        if result["snap_distance_m"] > policy.max_snap_distance_m:
            result["reason"] = {
                "code": "snap_distance_exceeded",
                "message": "Point is too far from the road network",
            }
        else:
            result.update(valid=True, node_ids=[str(n) for n in targets])
        return result

    result = {
        "data_pack": snapshot.data_pack_id,
        **identity(snapshot),
        "endpoint_policy_version": policy.version if policy else None,
        "origin": resolve(request.origin, getattr(request, "origin_node_id", None), False),
        "destination": resolve(
            request.destination, getattr(request, "destination_node_id", None), True
        ),
    }
    result["valid"] = result["origin"]["valid"] and result["destination"]["valid"]
    if not result["valid"]:
        raise EndpointError(422, "endpoint_rejected", resolution=result)
    return result


def route_endpoints(registry, snapshot, request, *, expected_identity=None):
    policies = getattr(registry, "endpoint_policies", {})
    result = validate_and_resolve_endpoints(
        snapshot, request, policies.get(snapshot.data_pack_id), expected_identity=expected_identity
    )
    source = int(result["origin"]["node_ids"][0])
    targets = tuple(int(n) for n in result["destination"]["node_ids"])
    # Keep EU coordinate multi-target semantics even when a group has one state.
    target = (
        targets if request.destination is not None and snapshot.coordinate_endpoints else targets[0]
    )
    return source, target


@dataclass(frozen=True)
class PackMetadata:
    graph_version: str
    network_release_id: str
    bbox: tuple
    kind: str
    synthetic: bool
    policy_version: str | None = None


class PackCatalog:
    """Routing metadata, independent from the database and native availability."""

    def __init__(self, registry):
        from etl.manifest import load_manifest

        self.registry = registry
        release = ROOT / "data/packs/eu-nl-de-be-2024/routing"
        eu = json.loads((release / "release.json").read_text(encoding="utf-8"))
        controls = json.loads((release / "control-routes.json").read_text(encoding="utf-8"))
        demo = load_manifest(ROOT / "data/sample/dev-mini/manifest.yaml")
        houston = load_manifest(ROOT / "data/sample/osm-houston-downtown/manifest.yaml")
        self.packs = {
            "dev-mini": PackMetadata(
                demo.graph_version,
                str(demo.network_release_id or 1),
                (-95.4, 29.75, -95.34, 29.77),
                "synthetic",
                True,
            ),
            "osm-houston-downtown": PackMetadata(
                houston.graph_version,
                str(houston.network_release_id),
                (-95.377, 29.748, -95.365, 29.758),
                "extract",
                False,
            ),
            "eu-nl-de-be-2024": PackMetadata(
                eu["graph_version"],
                str(controls["network_release_id"]),
                (4.3, 49.9, 8.9, 52.0),
                "major-road-corridor",
                False,
                eu["policy_version"],
            ),
        }
        for pack, entry in getattr(registry, "_entries", {}).items():
            snapshot = entry.snapshot
            previous = self.packs.get(pack)
            if previous:
                self.packs[pack] = PackMetadata(
                    snapshot.graph_version,
                    str(snapshot.network_release_id),
                    previous.bbox,
                    previous.kind,
                    previous.synthetic,
                    previous.policy_version
                    if previous.graph_version == snapshot.graph_version
                    else None,
                )
            elif snapshot.nodes:
                bounds = (
                    min(n.lon for n in snapshot.nodes),
                    min(n.lat for n in snapshot.nodes),
                    max(n.lon for n in snapshot.nodes),
                    max(n.lat for n in snapshot.nodes),
                )
                self.packs[pack] = PackMetadata(
                    snapshot.graph_version,
                    str(snapshot.network_release_id),
                    bounds,
                    "extract",
                    False,
                )

    def metadata(self, pack):
        if pack not in self.packs:
            raise EndpointError(404, "unknown_data_pack", data_pack=pack)
        return self.packs[pack]

    def snapshot(self, pack):
        self.metadata(pack)
        try:
            return self.registry.entry_for(pack).snapshot
        except ValueError:
            raise EndpointError(503, "graph_not_loaded", data_pack=pack) from None

    def search_context(self, pack):
        meta = self.metadata(pack)
        policy = getattr(self.registry, "endpoint_policies", {}).get(pack)
        # Only use a policy bound to this exact metadata, never a stale coverage override.
        if policy and (
            policy.graph_version != meta.graph_version
            or policy.network_release_id != meta.network_release_id
        ):
            raise EndpointError(409, "endpoint_policy_identity_mismatch", data_pack=pack)
        return GeocodingContext(
            pack,
            meta.graph_version,
            policy.version if policy else meta.graph_version,
            policy.bbox if policy else meta.bbox,
        )

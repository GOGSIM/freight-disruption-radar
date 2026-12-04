"""Explicit W17 fixture policies and fake native graph; never production defaults."""

from backend.app.endpoint_policy import EndpointPolicy
from backend.app.main import create_app
from backend.tests.test_routing_adapter import fake_registry, fake_router_module


def fixture_registry():
    return fake_registry(fake_router_module())


def fixture_policy(snapshot, **overrides):
    values = dict(
        data_pack=snapshot.data_pack_id,
        graph_version=snapshot.graph_version,
        network_release_id=str(snapshot.network_release_id),
        version="test-snap-v1",
        bbox=(-95.41, 29.74, -95.33, 29.78),
        max_snap_distance_m=100,
    )
    return EndpointPolicy(**{**values, **overrides})


def fixture_app(*, registry=None, policies=None, **kwargs):
    registry = registry if registry is not None else fixture_registry()
    if policies is None:
        policies = {"dev-mini": fixture_policy(registry.entry_for("dev-mini").snapshot)}
    return create_app(
        router_registry=registry,
        endpoint_policies=policies,
        capability_probe=lambda: {"database": False, "scenario_read": False},
        **kwargs,
    )


def resolve_request(snapshot, version="test-snap-v1"):
    return dict(
        data_pack=snapshot.data_pack_id,
        graph_version=snapshot.graph_version,
        network_release_id=str(snapshot.network_release_id),
        endpoint_policy_version=version,
        origin={"lat": 29.75, "lon": -95.4},
        destination={"lat": 29.75, "lon": -95.34},
    )

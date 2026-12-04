import json
import math
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest
from fastapi.testclient import TestClient

from backend.app import scenario_store, scenarios
from backend.app.endpoint_policy import haversine_m, load_policies, route_endpoints
from backend.app.schemas import RouteCompareRequest
from backend.tests.w17_helpers import fixture_app, fixture_policy, fixture_registry, resolve_request
from etl.providers.road_graph import RoadCoordinateEndpoint, RoadNodeRecord

URL = "/api/v1/route-endpoints/resolve"


def test_resolve_success_distance_and_string_identity():
    app = fixture_app()
    payload = resolve_request(app.state.router_registry.entry_for("dev-mini").snapshot)
    with TestClient(app) as client:
        response = client.post(URL, json=payload)
    assert response.status_code == 200
    result = response.json()
    assert result["valid"] and result["network_release_id"] == "1"
    assert result["origin"]["node_ids"] == ["1"] and result["destination"]["node_ids"] == ["6"]
    assert result["origin"]["snap_distance_m"] == 0


@pytest.mark.parametrize(
    "coordinate,reason",
    [
        ({"lat": 0, "lon": 0}, "outside_coverage"),
        ({"lat": 29.76, "lon": -95.37}, "snap_distance_exceeded"),
    ],
)
def test_business_rejection_contains_both_sides_and_request_id(coordinate, reason):
    app = fixture_app()
    payload = resolve_request(app.state.router_registry.entry_for("dev-mini").snapshot)
    payload["origin"] = coordinate
    with TestClient(app) as client:
        response = client.post(URL, json=payload, headers={"X-Request-ID": "w17-rejection"})
    assert response.status_code == 422
    error = response.json()["error"]
    resolution = error["details"]["resolution"]
    assert resolution["origin"]["reason"]["code"] == reason
    assert resolution["origin"]["node_ids"] == [] and resolution["destination"]["valid"]
    assert error["request_id"] == response.headers["X-Request-ID"] == "w17-rejection"


@pytest.mark.parametrize(
    "lat,lon",
    [
        (True, -95.4),
        ("29.75", -95.4),
        (91, 0),
        (0, -181),
        (float("nan"), 0),
        (float("inf"), 0),
        (0, float("-inf")),
    ],
)
def test_strict_numeric_validation_applies_to_resolve_and_direct_routes(lat, lon):
    app = fixture_app()
    body = resolve_request(app.state.router_registry.entry_for("dev-mini").snapshot)
    body["origin"] = {"lat": lat, "lon": lon}
    route = {k: v for k, v in body.items() if k in ("data_pack", "origin", "destination")}
    with TestClient(app) as client:
        for url, payload in [
            (URL, body),
            ("/api/v1/routes/compare", route),
            ("/api/v1/routes/compare-diagnostics", route),
        ]:
            response = client.post(
                url, content=json.dumps(payload), headers={"Content-Type": "application/json"}
            )
            assert response.status_code == 422
            assert "errors" in response.json()["error"]["details"]


def test_exact_distance_threshold_is_inclusive():
    registry = fixture_registry()
    snapshot = registry.entry_for("dev-mini").snapshot
    distance = haversine_m(29.7501, -95.4, 29.75, -95.4)
    payload = resolve_request(snapshot)
    payload["origin"]["lat"] = 29.7501
    for limit, expected in [(distance, 200), (math.nextafter(distance, 0), 422)]:
        app = fixture_app(
            registry=registry,
            policies={"dev-mini": fixture_policy(snapshot, max_snap_distance_m=limit)},
        )
        with TestClient(app) as client:
            assert client.post(URL, json=payload).status_code == expected


def test_inclusive_bbox_boundary_and_outside():
    registry = fixture_registry()
    snapshot = registry.entry_for("dev-mini").snapshot
    policy = fixture_policy(snapshot, bbox=(-95.4, 29.75, -95.34, 29.77))
    app = fixture_app(registry=registry, policies={"dev-mini": policy})
    payload = resolve_request(snapshot)
    with TestClient(app) as client:
        assert client.post(URL, json=payload).status_code == 200
        payload["origin"]["lon"] = -95.400000001
        assert (
            client.post(URL, json=payload).json()["error"]["details"]["resolution"]["origin"][
                "reason"
            ]["code"]
            == "outside_coverage"
        )


@pytest.mark.parametrize(
    "field,value",
    [("graph_version", "old"), ("network_release_id", "2"), ("endpoint_policy_version", "old")],
)
def test_resolve_rejects_stale_identity(field, value):
    app = fixture_app()
    body = resolve_request(app.state.router_registry.entry_for("dev-mini").snapshot)
    body[field] = value
    with TestClient(app) as client:
        response = client.post(URL, json=body)
        assert response.status_code == 409
        assert response.json()["error"]["details"]["reason_code"] == "graph_identity_mismatch"


def test_no_policy_fails_closed_but_node_id_routes_continue():
    app = fixture_app(policies={})
    snapshot = app.state.router_registry.entry_for("dev-mini").snapshot
    with TestClient(app) as client:
        assert client.post(URL, json=resolve_request(snapshot)).status_code == 503
        assert (
            client.post(
                "/api/v1/routes/compare",
                json={"data_pack": "dev-mini", "origin_node_id": "1", "destination_node_id": "6"},
            ).status_code
            == 200
        )
        response = client.post(
            "/api/v1/routes/compare",
            json={
                "data_pack": "dev-mini",
                "origin": {"lat": 29.75, "lon": -95.4},
                "destination_node_id": "6",
            },
        )
        assert response.status_code == 503
        assert response.json()["error"]["details"]["reason_code"] == "endpoint_policy_unavailable"


@pytest.mark.parametrize(
    "origin,destination",
    [
        ({"origin_node_id": "1"}, {"destination_node_id": "6"}),
        ({"origin": {"lat": 29.75, "lon": -95.4}}, {"destination_node_id": "6"}),
        ({"origin_node_id": "1"}, {"destination": {"lat": 29.75, "lon": -95.34}}),
    ],
)
def test_legacy_and_mixed_input(origin, destination):
    with TestClient(fixture_app()) as client:
        assert (
            client.post(
                "/api/v1/routes/compare", json={"data_pack": "dev-mini", **origin, **destination}
            ).status_code
            == 200
        )


def test_zero_route_retains_null_geometry():
    with TestClient(fixture_app()) as client:
        response = client.post(
            "/api/v1/routes/compare",
            json={
                "data_pack": "dev-mini",
                "origin": {"lat": 29.75, "lon": -95.4},
                "destination": {"lat": 29.75, "lon": -95.4},
            },
        )
    assert response.status_code == 200
    assert response.json()["shortest"]["geometry"] is None
    assert response.json()["shortest"]["distance_m"] == 0


@pytest.mark.parametrize(
    "url,scenario",
    [
        ("/api/v1/routes/compare", False),
        ("/api/v1/routes/compare", True),
        ("/api/v1/routes/compare-diagnostics", False),
        ("/api/v1/routes/compare-diagnostics", True),
    ],
)
@pytest.mark.parametrize("with_risk_context", [False, True])
@pytest.mark.parametrize("point_case", ["outside", "demo-clicks"])
def test_all_boundaries_reject_before_inference_native_and_save(
    url, scenario, with_risk_context, point_case
):
    registry = fixture_registry()
    snapshot = registry.entry_for("dev-mini").snapshot
    graph = registry.entry_for("dev-mini").graph
    graph.shortest_path = Mock(side_effect=AssertionError("native must not run"))
    graph.scenario_path = Mock(side_effect=AssertionError("scenario must not run"))
    graph.compare_diagnostics = Mock(side_effect=AssertionError("diagnostics must not run"))
    risk = SimpleNamespace(predict=Mock(side_effect=AssertionError("predict must not run")))
    policies = None if point_case == "outside" else {"dev-mini": fixture_policy(
        snapshot, bbox=(-95.4, 29.75, -95.34, 29.77), max_snap_distance_m=500
    )}
    app = fixture_app(registry=registry, risk_service=risk, policies=policies)
    body = {"data_pack": "dev-mini", "origin": {"lat": 0, "lon": 0}, "destination_node_id": "6"}
    if point_case == "demo-clicks":
        del body["destination_node_id"]
        body.update(
            origin={"lat": 29.769131994115043, "lon": -95.38543786668535},
            destination={"lat": 29.755447257775813, "lon": -95.36125785612407},
        )
    if with_risk_context:
        body["risk_context"] = {
            "hazard_id": "dev-mini:noaa:NWS-2026-09-15-HOU-FLOOD",
            "impact_version": "intersects-v1",
            "risk_lambda": 2,
        }
    if scenario:
        body["scenario_id"] = "11111111-1111-4111-8111-111111111111"
    record = {
        "id": body.get("scenario_id"),
        "data_pack": "dev-mini",
        "graph_version": snapshot.graph_version,
        "network_release_id": snapshot.network_release_id,
        "overrides": [],
    }
    with (
        patch.object(scenarios, "_enabled"),
        patch.object(scenario_store, "get_scenario", return_value=record),
        patch.object(scenario_store, "save_result") as save,
    ):
        with TestClient(app) as client:
            response = client.post(url, json=body)
        assert response.status_code == 422, response.text
        assert response.json()["error"]["details"]["reason_code"] == "endpoint_rejected"
        if point_case == "demo-clicks":
            resolution = response.json()["error"]["details"]["resolution"]
            for side, endpoint, distance in (
                ("origin", "4", 533.6659548901303),
                ("destination", "3", 617.7593003616118),
            ):
                actual = resolution[side]
                assert actual["input"] == body[side]
                assert actual["physical_node_id"] == endpoint and actual["node_ids"] == []
                assert actual["reason"]["code"] == "snap_distance_exceeded"
                assert actual["max_snap_distance_m"] == 500
                assert actual["snap_distance_m"] == pytest.approx(distance, abs=1e-6)
        save.assert_not_called()
        risk.predict.assert_not_called()
        graph.shortest_path.assert_not_called()
        graph.scenario_path.assert_not_called()
        graph.compare_diagnostics.assert_not_called()


@pytest.mark.parametrize("url", ["/api/v1/routes/compare", "/api/v1/routes/compare-diagnostics"])
def test_optional_identity_preconditions_are_enforced(url):
    with TestClient(fixture_app()) as client:
        body = {"data_pack": "dev-mini", "origin_node_id": "1", "destination_node_id": "6"}
        assert (
            client.post(url, json=body, headers={"If-Routing-Graph-Version": "stale"}).status_code
            == 409
        )
        assert (
            client.post(url, json=body, headers={"If-Routing-Network-Release": "01"}).status_code
            == 422
        )


def test_eu_physical_states_and_same_point_neutral_target_are_preserved():
    registry = fixture_registry()
    entry = registry.entry_for("dev-mini")
    first = RoadNodeRecord(node_id=9223372036854775806, lat=29.75, lon=-95.4)
    arrival = RoadNodeRecord(node_id=-9223372036854775807, lat=29.75, lon=-95.4)
    snapshot = replace(
        entry.snapshot,
        nodes=(first, arrival),
        coordinate_endpoints=(
            RoadCoordinateEndpoint(123, first, (arrival.node_id, first.node_id)),
        ),
    )
    registry.endpoint_policies = {"dev-mini": fixture_policy(snapshot)}
    request = RouteCompareRequest(
        data_pack="dev-mini",
        origin={"lat": 29.75, "lon": -95.4},
        destination={"lat": 29.75, "lon": -95.4},
    )
    source, targets = route_endpoints(registry, snapshot, request)
    assert source == first.node_id and targets == (arrival.node_id, first.node_id)
    assert source in targets


@pytest.mark.parametrize("raw", ["{}", "[{}]", "not-json", "[true]"])
def test_bad_operator_policy_configuration_is_rejected(raw):
    with pytest.raises(ValueError):
        load_policies(raw)


def test_unknown_pack_and_known_unloaded_pack_are_distinct():
    app = fixture_app()
    body = resolve_request(app.state.router_registry.entry_for("dev-mini").snapshot)
    with TestClient(app) as client:
        body["data_pack"] = "missing"
        assert client.post(URL, json=body).status_code == 404
        body["data_pack"] = "eu-nl-de-be-2024"
        assert client.post(URL, json=body).status_code == 503


def test_stale_snap_policy_does_not_block_legacy_id_only_routes():
    registry = fixture_registry()
    snapshot = registry.entry_for("dev-mini").snapshot
    app = fixture_app(
        registry=registry, policies={"dev-mini": fixture_policy(snapshot, graph_version="old")}
    )
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/routes/compare",
            json={"data_pack": "dev-mini", "origin_node_id": "1", "destination_node_id": "6"},
        )
        assert response.status_code == 200
        body = {
            "data_pack": "dev-mini",
            "origin": {"lat": 29.75, "lon": -95.4},
            "destination_node_id": "6",
        }
        assert client.post("/api/v1/routes/compare", json=body).status_code == 409

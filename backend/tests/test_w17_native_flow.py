"""Real C++ flows, local catalog/fixture geocoder; not a live address/provider claim."""

import json
from pathlib import Path
from unittest.mock import patch

import httpx2
import pytest
from fastapi.testclient import TestClient

pytest.importorskip("freight_router_py")

from backend.app import scenario_store, scenarios
from backend.app.geocoding import GeocodingService
from backend.app.geocoding_providers.photon import PhotonProvider
from backend.app.main import create_app
from backend.app.routing import RouterRegistry
from backend.app.settings import GeocodingSettings
from backend.tests.test_geocoding import Clock
from backend.tests.w17_helpers import fixture_policy, resolve_request

ROOT = Path(__file__).resolve().parents[2]


def test_demo_search_resolve_native_route_and_immutable_scenario_outcomes():
    registry = RouterRegistry.from_data_packs(
        {"dev-mini": ROOT / "data/sample/dev-mini/manifest.yaml"}
    )
    snapshot = registry.entry_for("dev-mini").snapshot
    policy = fixture_policy(snapshot)
    app = create_app(router_registry=registry, endpoint_policies={"dev-mini": policy})
    body = resolve_request(snapshot)
    uuid = "11111111-1111-4111-8111-111111111111"
    result_id = "22222222-2222-4222-8222-222222222222"
    record = {
        "id": uuid,
        "data_pack": "dev-mini",
        "graph_version": snapshot.graph_version,
        "network_release_id": snapshot.network_release_id,
        "overrides": [{"edge_id": "103", "blocked": True, "risk_override": None}],
    }
    route = {"data_pack": "dev-mini", "origin": body["origin"], "destination": body["destination"]}
    with TestClient(app) as client:
        for query, side in [("terminal a", "origin"), ("terminal b", "destination")]:
            candidate = client.get(
                "/api/v1/geocoding/search", params={"data_pack": "dev-mini", "q": query}
            ).json()["candidates"][0]
            assert {k: candidate[k] for k in ("lat", "lon")} == body[side]
        assert client.post("/api/v1/route-endpoints/resolve", json=body).status_code == 200
        response = client.post("/api/v1/routes/compare", json=route)
        assert response.json()["shortest"]["edge_ids"] == ["101", "103", "105"]
        with (
            patch.object(scenarios, "_enabled"),
            patch.object(scenario_store, "get_scenario", return_value=record),
            patch.object(scenario_store, "save_result", return_value=result_id) as save,
        ):
            response = client.post("/api/v1/routes/compare", json={**route, "scenario_id": uuid})
            assert (
                response.status_code == 200 and "103" not in response.json()["shortest"]["edge_ids"]
            )
            assert response.headers["X-Scenario-Result-ID"] == result_id
            assert save.call_args.args[1] == "ok"
            record["overrides"] = [
                {"edge_id": edge, "blocked": True, "risk_override": None} for edge in ("101", "107")
            ]
            response = client.post("/api/v1/routes/compare", json={**route, "scenario_id": uuid})
            assert (
                response.status_code == 404
                and response.headers["X-Scenario-Result-ID"] == result_id
            )
            assert save.call_args.args[1] == "unreachable"
            response = client.post(
                "/api/v1/routes/compare-diagnostics", json={**route, "scenario_id": uuid}
            )
            assert (
                response.status_code == 200
                and response.json()["scenario"]["status"] == "unreachable"
            )
            assert response.headers["X-Scenario-Result-ID"] == result_id
            saved = {
                "id": result_id,
                "scenario_id": uuid,
                "status": "unreachable",
                "graph_version": snapshot.graph_version,
                "risk_version": "fixture-risk-v1",
                "request": route,
                "response": response.json(),
                "created_at": "2026-11-23T00:00:00Z",
            }
            registry.endpoint_policies = {}
            with patch.object(scenario_store, "get_result", return_value=saved):
                before = save.call_count
                assert (
                    client.get(f"/api/v1/scenarios/{uuid}/results/{result_id}").status_code == 200
                )
                assert save.call_count == before


def test_houston_fixture_search_resolve_matches_pinned_native_control():
    controls = json.loads(
        (ROOT / "data/sample/osm-houston-downtown/expected-route.json").read_text()
    )
    registry = RouterRegistry.from_data_packs(
        {"osm-houston-downtown": ROOT / "data/sample/osm-houston-downtown/manifest.yaml"}
    )
    snapshot = registry.entry_for("osm-houston-downtown").snapshot
    nodes = {str(n.node_id): n for n in snapshot.nodes}
    clock = Clock()

    def factory(options):
        def handler(request):
            key = (
                "origin_node_id"
                if request.url.params["q"] == "Fixture origin"
                else "destination_node_id"
            )
            node = nodes[controls[key]]
            return httpx2.Response(
                200,
                json={
                    "type": "FeatureCollection",
                    "features": [
                        {
                            "type": "Feature",
                            "geometry": {"type": "Point", "coordinates": [node.lon, node.lat]},
                            "properties": {
                                "osm_type": "N",
                                "osm_id": node.node_id,
                                "name": "Fixture control point",
                            },
                        }
                    ],
                },
            )

        return GeocodingService(
            options, PhotonProvider(options, transport=httpx2.MockTransport(handler)), clock=clock
        )

    policy = fixture_policy(snapshot, bbox=(-95.377, 29.748, -95.365, 29.758))
    app = create_app(
        router_registry=registry,
        endpoint_policies={snapshot.data_pack_id: policy},
        geocoding_options=GeocodingSettings(provider="photon"),
        geocoding_service_factory=factory,
    )
    body = {
        "data_pack": snapshot.data_pack_id,
        "graph_version": snapshot.graph_version,
        "network_release_id": str(snapshot.network_release_id),
        "endpoint_policy_version": policy.version,
    }
    with TestClient(app) as client:
        for query, side in [("Fixture origin", "origin"), ("Fixture destination", "destination")]:
            clock.now += 1
            response = client.get(
                "/api/v1/geocoding/search", params={"data_pack": snapshot.data_pack_id, "q": query}
            )
            assert response.status_code == 200
            selected = response.json()["candidates"][0]
            body[side] = {k: selected[k] for k in ("lat", "lon")}
        resolved = client.post("/api/v1/route-endpoints/resolve", json=body)
        assert resolved.status_code == 200
        route = client.post(
            "/api/v1/routes/compare",
            json={k: v for k, v in body.items() if k in ("data_pack", "origin", "destination")},
        )
        assert route.status_code == 200
        assert route.json()["shortest"]["edge_ids"] == controls["edge_ids"]
        assert route.json()["shortest"]["distance_m"] == pytest.approx(
            controls["distance_m"], abs=0.01
        )


def test_recorded_houston_addresses_preserve_unreachable_and_nonzero_native_route():
    """D4 candidate replay through full backend/C++; no public Photon call."""
    from scripts.verify_w17_origin import address_evidence
    from scripts.w17_origin_checks import Reply, verify_address_pair

    registry = RouterRegistry.from_data_packs(
        {"osm-houston-downtown": ROOT / "data/sample/osm-houston-downtown/manifest.yaml"}
    )
    snapshot = registry.entry_for("osm-houston-downtown").snapshot
    policy = fixture_policy(
        snapshot,
        version="w17-p1-test-bbox-v1",
        bbox=(-95.377, 29.748, -95.365, 29.758),
        max_snap_distance_m=500,
    )
    matrix = address_evidence(
        {"endpoint-policies.test.json": []},
        ["hou-2-d4-unreachable", "hou-ymca-cathedral"],
        recorded=True,
    )
    app = create_app(router_registry=registry, endpoint_policies={"osm-houston-downtown": policy})
    with TestClient(app) as client:

        def call(path, payload=None, **kwargs):
            response = client.post(path, json=payload, **kwargs)
            return Reply(response.status_code, dict(response.headers), response.content)

        outcomes = [
            verify_address_pair(
                call,
                case["resolve_request"],
                {"bbox": policy.bbox, "max_snap_distance_m": 500},
                forward_status=case["forward_status"],
                reverse_status=case["reverse_status"],
            )
            for case in matrix["resolve-cases.json"]
        ]
    assert outcomes[0]["forward_status"] == outcomes[0]["reverse_status"] == 404
    assert outcomes[0]["physical_node_ids"] == {"origin": "6905285054", "destination": "151973254"}
    assert outcomes[1]["forward_distance_m"] == pytest.approx(261.309)
    assert outcomes[1]["physical_node_ids"] == {"origin": "6905285054", "destination": "152700521"}

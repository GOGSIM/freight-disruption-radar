from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import httpx2
import pytest
from fastapi.testclient import TestClient

from backend.app.geocoding import GeocodingService
from backend.app.geocoding_providers.photon import PhotonProvider
from backend.app.main import create_app
from backend.app.routing import RouterRegistry
from backend.app.settings import GeocodingSettings
from backend.tests.w17_helpers import fixture_app, fixture_registry

URL = "/api/v1/data-packs/"


def test_database_model_and_native_readiness_are_independent():
    risk = SimpleNamespace(predict=Mock(side_effect=AssertionError("No inference")))
    with TestClient(fixture_app(risk_service=risk)) as client:
        response = client.get(URL + "dev-mini/capabilities")
        assert response.status_code == 200
        result = response.json()
        caps = result["capabilities"]
        assert result["ready"] is True
        assert caps["analytics"]["state"] == caps["ml"]["state"] == "unavailable"
        assert caps["geocoding"]["state"] == "ready"
        assert result["endpoint_policy"]["status"] == "active"
    risk.predict.assert_not_called()


def test_native_missing_does_not_disable_catalog_or_implicit_search():
    registry = fixture_registry()
    registry.entry_for("dev-mini").graph = None
    with TestClient(fixture_app(registry=registry, policies={})) as client:
        result = client.get(URL + "dev-mini/capabilities").json()
        assert not result["ready"] and result["endpoint_policy"] is None
        assert result["capabilities"]["geocoding"]["state"] == "ready"
        assert (
            client.get(
                "/api/v1/geocoding/search", params={"data_pack": "dev-mini", "q": "terminal a"}
            ).status_code
            == 200
        )


def test_known_unloaded_eu_and_unknown_pack():
    with TestClient(fixture_app()) as client:
        response = client.get(URL + "eu-nl-de-be-2024/capabilities")
        assert response.status_code == 200
        result = response.json()
        assert result["graph"] is None and not result["ready"]
        assert result["capabilities"]["ml"]["state"] == "unsupported"
        assert client.get(URL + "missing/capabilities").status_code == 404


def test_houston_unapproved_ml_never_becomes_ready():
    with TestClient(
        fixture_app(risk_service=SimpleNamespace(bundle=object(), approved_data_packs=set()))
    ) as client:
        result = client.get(URL + "osm-houston-downtown/capabilities").json()
    assert result["capabilities"]["ml"]["reasons"][0]["code"] == "houston_model_not_approved"


def test_capabilities_do_not_probe_public_provider_and_observe_real_request_outcomes():
    calls = []

    def factory(settings):
        def handler(request):
            calls.append(request)
            return httpx2.Response(429, headers={"Retry-After": "3"})

        return GeocodingService(
            settings, PhotonProvider(settings, transport=httpx2.MockTransport(handler))
        )

    app = fixture_app(
        geocoding_options=GeocodingSettings(provider="photon"), geocoding_service_factory=factory
    )
    with TestClient(app) as client:
        result = client.get(URL + "osm-houston-downtown/capabilities").json()
        assert result["capabilities"]["geocoding"]["state"] == "unknown" and calls == []
        assert (
            client.get(
                "/api/v1/geocoding/search",
                params={"data_pack": "osm-houston-downtown", "q": "address"},
            ).status_code
            == 429
        )
        result = client.get(URL + "osm-houston-downtown/capabilities").json()
        assert result["capabilities"]["geocoding"]["reasons"][0]["code"] == "provider_rate_limited"
        assert len(calls) == 1


def test_write_and_analytics_context_not_claimed_by_metadata_only(monkeypatch):
    from backend.app import db

    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("SCENARIO_WRITE_ENABLED", "1")
    monkeypatch.setattr(db, "is_configured", lambda: True)
    registry = fixture_registry()
    app = create_app(
        router_registry=registry,
        endpoint_policies={},
        risk_service=SimpleNamespace(bundle=object()),
        capability_probe=lambda: {"database": True, "scenario_read": True},
    )
    with TestClient(app) as client:
        caps = client.get(URL + "dev-mini/capabilities").json()["capabilities"]
        assert caps["scenarios"]["read"]["state"] == "ready"
        assert caps["scenarios"]["write"]["state"] == "unknown"
        assert caps["analytics"]["state"] == caps["ml"]["state"] == "unknown"
        caps = client.get(
            URL + "dev-mini/capabilities", headers={"Origin": "https://wrong.example"}
        ).json()["capabilities"]
        assert caps["scenarios"]["read"]["reasons"][0]["code"] == "origin_not_allowed"


def test_probe_is_cached_and_no_dummy_writes_occur(monkeypatch):
    from backend.app import scenario_store

    save = Mock(side_effect=AssertionError("No dummy writes"))
    monkeypatch.setattr(scenario_store, "save_result", save)
    probe = Mock(return_value={"database": False})
    app = create_app(
        router_registry=fixture_registry(), endpoint_policies={}, capability_probe=probe
    )
    with TestClient(app) as client:
        client.get(URL + "dev-mini/capabilities")
        client.get(URL + "osm-houston-downtown/capabilities")
    assert probe.call_count == 1
    save.assert_not_called()


def test_small_eu_sample_does_not_claim_full_graph_construction_policy():
    root = Path(__file__).resolve().parents[2]
    registry = RouterRegistry.from_data_packs(
        {"eu-nl-de-be-2024": root / "data/sample/eu-osm-offline/manifest.yaml"},
        preload_graphs=False,
    )
    with TestClient(fixture_app(registry=registry, policies={})) as client:
        result = client.get(URL + "eu-nl-de-be-2024/capabilities").json()
        assert result["graph"]["graph_version"].startswith("eu-osm-sample-")
        assert result["graph"]["policy_version"] is None


def test_approved_houston_manual_risk_is_context_unknown_instead_of_unsupported(monkeypatch):
    from backend.app import db

    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("SCENARIO_WRITE_ENABLED", "1")
    monkeypatch.setattr(db, "is_configured", lambda: True)
    app = create_app(
        router_registry=fixture_registry(),
        endpoint_policies={},
        risk_service=SimpleNamespace(bundle=object(), approved_data_packs={"osm-houston-downtown"}),
        capability_probe=lambda: {"database": True, "scenario_read": True},
    )
    with TestClient(app) as client:
        capabilities = client.get(URL + "osm-houston-downtown/capabilities").json()["capabilities"]
        assert capabilities["ml"]["state"] == "unknown"
        assert capabilities["scenarios"]["manual_risk"]["state"] == "unknown"


@pytest.fixture
def scenario_capability_app(monkeypatch):
    """Real capability/Origin guards, observed DB fixture, native self-check fixture."""
    from backend.app import db, scenario_store

    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("SCENARIO_WRITE_ENABLED", "1")
    monkeypatch.setattr(db, "is_configured", lambda: True)
    forbidden = Mock(
        side_effect=AssertionError("Capabilities must not read geometry, route scenarios or write")
    )
    monkeypatch.setattr(db, "road_features", forbidden)
    monkeypatch.setattr(db, "route_edge_geometries", forbidden)
    monkeypatch.setattr(scenario_store, "create_scenario", forbidden)
    monkeypatch.setattr(scenario_store, "save_result", forbidden)
    registry = RouterRegistry.from_data_packs(
        {
            "osm-houston-downtown": Path(__file__).resolve().parents[2]
            / "data/sample/osm-houston-downtown/manifest.yaml"
        },
        preload_graphs=False,
    )
    entry = registry.entry_for("osm-houston-downtown")
    graph = SimpleNamespace(
        data_pack_id=entry.snapshot.data_pack_id,
        graph_version=entry.snapshot.graph_version,
        network_release_id=entry.snapshot.network_release_id,
        shortest_path=Mock(return_value={"status": "ok"}),
        scenario_path=forbidden,
    )
    entry.graph = graph

    def make(*, database=True):
        return create_app(
            router_registry=registry,
            endpoint_policies={},
            risk_service=SimpleNamespace(predict=forbidden, approved_data_packs=set()),
            capability_probe=lambda: {"database": database, "scenario_read": database},
        )

    yield make, entry, graph
    forbidden.assert_not_called()


@pytest.mark.parametrize("mode", ["file", "postgis"])
def test_supported_native_blocking_remains_explicit_unknown_for_unverified_geometry(
    scenario_capability_app, monkeypatch, mode
):
    make, _entry, graph = scenario_capability_app
    monkeypatch.setenv("ROUTING_GEOMETRY_SOURCE", mode)
    with TestClient(make()) as client:
        for _ in range(2):
            response = client.get(URL + "osm-houston-downtown/capabilities")
            assert response.status_code == 200
            result = response.json()
            caps = result["capabilities"]
            assert caps["routing"]["state"] == ("ready" if mode == "file" else "unknown")
            assert result["ready"] is (mode == "file")
            assert caps["scenarios"]["read"]["state"] == "ready"
            assert caps["scenarios"]["write"]["state"] == "unknown"
            blocking = caps["scenarios"]["blocking"]
            assert blocking["state"] == "unknown"
            reasons = {reason["code"] for reason in blocking["reasons"]}
            assert "write_not_verified" in reasons
            assert ("geometry_not_verified" in reasons) is (mode == "postgis")
            assert caps["scenarios"]["manual_risk"]["state"] == "unsupported"
    graph.shortest_path.assert_called_once()


@pytest.mark.parametrize("mode", ["file", "postgis"])
@pytest.mark.parametrize(
    "failure",
    [
        "missing_native",
        "failed_selfcheck",
        "raises_selfcheck",
        "wrong_snapshot",
        "missing_shortest",
        "missing_scenario",
        "noncallable_scenario",
    ],
)
def test_unverified_geometry_never_masks_native_or_scenario_path_failures(
    scenario_capability_app, monkeypatch, mode, failure
):
    make, entry, graph = scenario_capability_app
    monkeypatch.setenv("ROUTING_GEOMETRY_SOURCE", mode)
    if failure == "missing_native":
        entry.graph = None
    elif failure == "failed_selfcheck":
        graph.shortest_path.return_value = {"status": "unreachable"}
    elif failure == "raises_selfcheck":
        graph.shortest_path.side_effect = RuntimeError("native failed")
    elif failure == "wrong_snapshot":
        graph.graph_version = "another-snapshot"
    elif failure == "missing_shortest":
        graph.shortest_path = None
    elif failure == "missing_scenario":
        del graph.scenario_path
    elif failure == "noncallable_scenario":
        graph.scenario_path = "not callable"
    with TestClient(make()) as client:
        caps = client.get(URL + "osm-houston-downtown/capabilities").json()["capabilities"]
    assert caps["scenarios"]["blocking"]["state"] == "unavailable"
    assert caps["scenarios"]["blocking"]["reasons"][0]["code"] == "scenario_native_unavailable"
    assert caps["scenarios"]["write"]["state"] == "unknown"
    if failure not in {"missing_scenario", "noncallable_scenario"}:
        assert caps["routing"]["state"] == "unavailable"


@pytest.mark.parametrize(
    "guard,reason",
    [
        ("database", "database_unavailable"),
        ("disabled", "scenario_disabled"),
        ("origin", "origin_not_allowed"),
    ],
)
def test_postgis_blocking_preserves_database_write_and_origin_guards(
    scenario_capability_app, monkeypatch, guard, reason
):
    make, _entry, _graph = scenario_capability_app
    monkeypatch.setenv("ROUTING_GEOMETRY_SOURCE", "postgis")
    if guard == "disabled":
        monkeypatch.setenv("SCENARIO_WRITE_ENABLED", "0")
    with TestClient(make(database=guard != "database")) as client:
        headers = {"Origin": "https://wrong.example"} if guard == "origin" else {}
        caps = client.get(URL + "osm-houston-downtown/capabilities", headers=headers).json()[
            "capabilities"
        ]
    for name in ("read", "write", "blocking"):
        assert caps["scenarios"][name]["state"] == "unavailable"
        assert caps["scenarios"][name]["reasons"][0]["code"] == reason

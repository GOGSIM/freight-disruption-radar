from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import httpx2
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

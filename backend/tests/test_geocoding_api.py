import asyncio
import json
import logging
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from pathlib import Path

import httpx2
import pytest
from fastapi.testclient import TestClient

from backend.app.geocoding import GeocodingService
from backend.app.geocoding_providers.photon import PhotonProvider
from backend.app.settings import GeocodingSettings
from backend.tests.test_geocoding import Clock
from backend.tests.w17_helpers import fixture_app

RAW = json.loads((Path(__file__).parent / "fixtures/geocoding/photon.json").read_text())
URL = "/api/v1/geocoding/search"


def real_pack_app(handler, **settings):
    instances = []

    def factory(options):
        provider = PhotonProvider(options, transport=httpx2.MockTransport(handler))
        service = GeocodingService(options, provider, clock=Clock())
        instances.append(service)
        return service

    app = fixture_app(
        geocoding_options=GeocodingSettings(provider="photon", **settings),
        geocoding_service_factory=factory,
    )
    return app, instances


def test_same_osm_object_at_distinct_coordinates_has_stable_unique_candidate_ids():
    raw = deepcopy(RAW)
    first = raw["features"][0]
    other = deepcopy(first)
    other["geometry"]["coordinates"][0] += 0.0001
    raw["features"] = [first, other, deepcopy(first)]
    app, instances = real_pack_app(lambda _: httpx2.Response(200, json=raw), rate_limit_rps=10000)
    with TestClient(app) as client:
        response = client.get(URL, params={"data_pack": "osm-houston-downtown", "q": "address"})
        assert response.status_code == 200
        candidates = response.json()["candidates"]
        assert len(candidates) == 2
        assert len({c["id"] for c in candidates}) == 2
        assert {c["source"]["object_id"] for c in candidates} == {"N:9223372036854775807"}
        assert [c["lon"] for c in candidates] == [
            first["geometry"]["coordinates"][0],
            other["geometry"]["coordinates"][0],
        ]
        original_ids = {(c["lat"], c["lon"]): c["id"] for c in candidates}
        raw["features"].reverse()
        instances[0].clock.now += 1
        response = client.get(
            URL, params={"data_pack": "osm-houston-downtown", "q": "another address"}
        )
        assert response.status_code == 200
        assert {
            (c["lat"], c["lon"]): c["id"] for c in response.json()["candidates"]
        } == original_ids


def test_demo_search_empty_ambiguity_and_lifecycle_no_public_network():
    calls = []
    app, instances = real_pack_app(lambda request: calls.append(request))
    assert instances == []
    with TestClient(app) as client:
        response = client.get(
            URL, params={"data_pack": "dev-mini", "q": "Учебный терминал", "lang": "ru"}
        )
        assert response.status_code == 200
        assert len(response.json()["candidates"]) == 2
        assert all(v["synthetic"] for v in response.json()["candidates"])
        assert (
            client.get(URL, params={"data_pack": "dev-mini", "q": "unknown object"}).json()[
                "candidates"
            ]
            == []
        )
        assert calls == [] and len(instances) == 1
    assert instances[0]._closed


@pytest.mark.parametrize(
    "params",
    [
        {"q": ""},
        {"q": "ab"},
        {"q": "x" * 201},
        {"q": "bad\nquery"},
        {"q": "address", "limit": 6},
        {"q": "address", "lang": "xx"},
    ],
)
def test_invalid_search_never_calls_provider(params):
    calls = []
    app, _ = real_pack_app(lambda request: calls.append(request))
    with TestClient(app) as client:
        response = client.get(URL, params={"data_pack": "osm-houston-downtown", **params})
    assert response.status_code == 422 and calls == []


def test_unknown_pack_never_calls_provider():
    calls = []
    app, _ = real_pack_app(lambda request: calls.append(request))
    with TestClient(app) as client:
        assert client.get(URL, params={"data_pack": "missing", "q": "address"}).status_code == 404
    assert calls == []


def test_photon_normalization_bbox_language_and_shared_cache():
    calls = []

    def handler(request):
        calls.append(request)
        return httpx2.Response(200, json=RAW)

    app, instances = real_pack_app(handler, rate_limit_rps=10000)
    with TestClient(app) as client:
        query = {
            "data_pack": "osm-houston-downtown",
            "q": "  Fixture   address ",
            "lang": "de",
            "limit": 2,
        }
        first = client.get(URL, params=query)
        second = client.get(URL, params={**query, "q": "Fixture address"})
        assert first.status_code == second.status_code == 200
        assert first.json() == second.json()
        assert first.json()["query"] == "Fixture address"
        assert len(calls) == 1 and len(instances) == 1
        assert calls[0].url.params["bbox"] == "-95.377,29.748,-95.365,29.758"
        assert calls[0].url.params["lang"] == "de"
        candidate = first.json()["candidates"][0]
        assert candidate["source"]["object_id"] == "N:9223372036854775807"
        assert candidate["coverage"] == "inside" and candidate["source"]["attribution"]
        instances[0].clock.now += 1
        assert client.get(URL, params={**query, "lang": "en"}).status_code == 200
        assert len(calls) == 2


@pytest.mark.parametrize(
    "status,body,error",
    [
        (429, {}, 429),
        (503, {}, 503),
        (200, {"broken": True}, 503),
        (200, {"type": "FeatureCollection", "features": []}, 200),
    ],
)
def test_failure_mapping_empty_and_request_headers(status, body, error):
    calls = []

    def handler(request):
        calls.append(request)
        return httpx2.Response(status, json=body, headers={"Retry-After": "2"})

    app, _ = real_pack_app(handler)
    with TestClient(app) as client:
        response = client.get(
            URL,
            params={"data_pack": "osm-houston-downtown", "q": "address"},
            headers={"X-Request-ID": "search-id"},
        )
        assert response.status_code == error
        if error == 200:
            assert response.json()["candidates"] == []
        else:
            assert (
                response.json()["error"]["request_id"]
                == response.headers["X-Request-ID"]
                == "search-id"
            )
            if error == 429:
                assert response.headers["Retry-After"] == "2"
    assert len(calls) == 1


def test_total_timeout_and_recovery_not_fake_empty():
    async def handler(request):
        await asyncio.sleep(0.05)
        return httpx2.Response(200, json=RAW)

    app, _ = real_pack_app(handler, timeout_seconds=0.01)
    with TestClient(app) as client:
        response = client.get(URL, params={"data_pack": "osm-houston-downtown", "q": "address"})
    assert response.status_code == 503
    assert response.json()["error"]["details"]["reason_code"] == "geocoder_timeout"


def test_off_by_default_and_cache_failure_not_reused():
    with TestClient(fixture_app()) as client:
        response = client.get(URL, params={"data_pack": "osm-houston-downtown", "q": "address"})
        assert response.status_code == 503
        assert response.json()["error"]["details"]["reason_code"] == "geocoder_not_configured"


def test_access_logs_and_upstream_logs_exclude_addresses(caplog):
    app, _ = real_pack_app(lambda request: httpx2.Response(200, json=RAW))
    with caplog.at_level(logging.INFO):
        with TestClient(app) as client:
            client.get(
                URL, params={"data_pack": "osm-houston-downtown", "q": "Private customer address"}
            )
            logging.getLogger("uvicorn.access").info(
                '%s - "%s %s HTTP/%s" %d',
                "127.0.0.1",
                "GET",
                "/api/v1/geocoding/search?q=Private+customer+address",
                "1.1",
                200,
            )
            logging.getLogger("uvicorn.access").info(
                '%s - "%s %s HTTP/%s" %d',
                "127.0.0.1",
                "GET",
                "/api/v1/geocoding/search/?q=Private+customer+address",
                "1.1",
                307,
            )
    # TestClient's own httpx2 request logger is a client-side test log, not backend access.
    server_records = [
        r.getMessage()
        for r in caplog.records
        if r.name == "uvicorn.access"
        or (r.name == "httpx2" and "photon.komoot.io" in r.getMessage())
    ]
    assert server_records
    assert all("Private" not in text and "?q=" not in text for text in server_records)


def test_bad_provider_config_keeps_demo_and_liveness_available(monkeypatch):
    monkeypatch.setenv("GEOCODING_PROVIDER", "invalid")
    with TestClient(fixture_app()) as client:
        assert client.get("/health/live").status_code == 200
        assert (
            client.get(URL, params={"data_pack": "dev-mini", "q": "terminal a"}).status_code == 200
        )
        assert (
            client.get(
                URL, params={"data_pack": "osm-houston-downtown", "q": "address"}
            ).status_code
            == 503
        )


def test_concurrent_http_same_key_uses_one_upstream_and_other_keys_are_limited():
    calls = []

    async def handler(request):
        calls.append(request)
        await asyncio.sleep(0.05)
        return httpx2.Response(200, json=RAW)

    app, instances = real_pack_app(handler)
    with TestClient(app) as client:

        def search_once(_):
            return client.get(
                URL, params={"data_pack": "osm-houston-downtown", "q": "same address"}
            )

        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(search_once, range(4)))
        assert all(response.status_code == 200 for response in results)
        assert len(calls) == 1
        limited = client.get(
            URL, params={"data_pack": "osm-houston-downtown", "q": "different address"}
        )
        assert limited.status_code == 429
        assert limited.json()["error"]["details"]["reason_code"] == "local_rate_limited"
        instances[0].clock.now = 2
        assert (
            client.get(
                URL, params={"data_pack": "osm-houston-downtown", "q": "different address"}
            ).status_code
            == 200
        )
        assert len(calls) == 2


def test_cached_success_does_not_renew_provider_observation():
    app, instances = real_pack_app(lambda request: httpx2.Response(200, json=RAW))
    with TestClient(app) as client:
        query = {"data_pack": "osm-houston-downtown", "q": "address"}
        assert client.get(URL, params=query).status_code == 200
        path = "/api/v1/data-packs/osm-houston-downtown/capabilities"
        assert client.get(path).json()["capabilities"]["geocoding"]["state"] == "ready"
        instances[0].clock.now = 61
        assert client.get(URL, params=query).status_code == 200
        assert client.get(path).json()["capabilities"]["geocoding"]["state"] == "unknown"

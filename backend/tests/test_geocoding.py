"""Offline behavior checks. No public Photon calls, DB, native binding or pytest plugins."""
from __future__ import annotations

import asyncio
import copy
import csv
import json
import logging
from dataclasses import asdict, replace
from pathlib import Path

import httpx2
import pytest

from backend.app.geocoding import (
    GeocodingBadResponse, GeocodingContext, GeocodingNotConfigured,
    GeocodingRateLimited, GeocodingService, GeocodingTimeout, GeocodingUnavailable,
)
from backend.app.geocoding_providers.photon import (
    MAX_BODY_BYTES, PhotonProvider, normalize_photon, retry_after_seconds,
)
from backend.app.settings import GeocodingSettings, geocoding_settings

ROOT = Path(__file__).resolve().parents[2]
RAW = json.loads((Path(__file__).parent / "fixtures/geocoding/photon.json").read_text(encoding="utf-8"))
CONTEXT = GeocodingContext("osm-houston-downtown", "fixture-graph", "fixture-coverage", (-95.377, 29.748, -95.365, 29.758))
SETTINGS = GeocodingSettings(provider="photon")


@pytest.fixture(autouse=True)
def prohibit_public_network(monkeypatch):
    async def forbidden(*args, **kwargs):
        raise AssertionError("Offline suite must inject a transport")
    monkeypatch.setattr(httpx2.AsyncHTTPTransport, "handle_async_request", forbidden)


class Clock:
    now = 0.0

    def __call__(self):
        return self.now


class Provider:
    def __init__(self, result=None):
        self.result = normalize_photon(RAW) if result is None else result
        self.calls = 0
        self.closed = 0
        self.failure = None

    async def search(self, *args):
        self.calls += 1
        if self.failure:
            raise self.failure
        await asyncio.sleep(0)
        return self.result

    async def aclose(self):
        self.closed += 1


def test_normalization_labels_coordinates_ids_and_deduplication():
    raw = copy.deepcopy(RAW)
    raw["features"].append(raw["features"][0])
    values = normalize_photon(raw)
    assert len(values) == 2
    assert (values[0].lat, values[0].lon) == (29.753, -95.371)
    assert values[0].id.startswith("photon:N:9223372036854775807:")
    assert values[1].source.object_id == "W:-9223372036854775808"
    assert values[1].label == "Fixture Straße 10, Houston"
    assert values[0].source.attribution_url == "https://www.openstreetmap.org/copyright"
    assert values[0].coverage == "unknown"


def test_stable_fallback_missing_name_and_partial_invalid_features():
    raw = copy.deepcopy(RAW)
    raw["features"][1]["properties"].pop("osm_id")
    raw["features"].append({"type": "Feature", "geometry": None})
    a, b = normalize_photon(raw), normalize_photon(copy.deepcopy(raw))
    assert a == b and len(a) == 2
    assert a[1].id.startswith("photon:fingerprint:")


@pytest.mark.parametrize("coords", [[True, 1], [0, False], [float("nan"), 0], [0, float("inf")], [181, 0], [0, -91], ["5", 50], [5], None, [10**500, 0]])
def test_invalid_coordinates_never_become_fake_empty_success(coords):
    raw = copy.deepcopy(RAW)
    raw["features"] = raw["features"][:1]
    raw["features"][0]["geometry"]["coordinates"] = coords
    with pytest.raises(GeocodingBadResponse):
        normalize_photon(raw)


@pytest.mark.parametrize("raw", [None, {}, {"type": "FeatureCollection", "features": {}}, {"type": "FeatureCollection", "features": [None]}, {"type": "FeatureCollection", "features": [{}] * 51}])
def test_invalid_payloads(raw):
    with pytest.raises(GeocodingBadResponse):
        normalize_photon(raw)


@pytest.mark.parametrize("mutation", [
    {"osm_id": 1.5}, {"osm_id": "01"}, {"osm_id": "9223372036854775808"},
    {"osm_id": True}, {"osm_type": "X"}, {"osm_type": []}, {"name": None, "city": "City alone"},
])
def test_invalid_identity_or_missing_label(mutation):
    raw = copy.deepcopy(RAW)
    raw["features"] = raw["features"][:1]
    raw["features"][0]["properties"].update(mutation)
    with pytest.raises(GeocodingBadResponse):
        normalize_photon(raw)


@pytest.mark.parametrize("kwargs", [
    {"provider": "nominatim"}, {"provider_url": "https://user:password@host"},
    {"provider_url": "https://host/api"}, {"provider_url": "https://host?q=private"},
    {"provider_url": "https://host/#fragment"}, {"provider_url": "http://public.example"},
    {"provider_url": "https://host:99999"}, {"timeout_seconds": float("nan")},
    {"timeout_seconds": 11}, {"timeout_seconds": 0}, {"cache_max_entries": True},
    {"cache_ttl_seconds": 3601}, {"rate_limit_rps": 0}, {"user_agent": "bad\nheader"},
])
def test_invalid_server_settings(kwargs):
    with pytest.raises(ValueError):
        GeocodingSettings(**kwargs)


def test_settings_explicit_mapping_and_env_precedence(monkeypatch):
    from backend.app import settings
    monkeypatch.setattr(settings, "_DOTENV", {"GEOCODING_PROVIDER": "photon"})
    monkeypatch.setenv("GEOCODING_PROVIDER", "off")
    assert geocoding_settings().provider == "off"
    assert geocoding_settings({}).provider == "off"
    monkeypatch.delenv("GEOCODING_PROVIDER")
    assert geocoding_settings().provider == "photon"
    assert geocoding_settings({}).provider == "off"
    assert GeocodingSettings(provider_url="http://127.0.0.1:2322").provider_url
    with pytest.raises(ValueError):
        geocoding_settings({"GEOCODING_TIMEOUT_SECONDS": "secret-invalid"})


def test_cache_hit_positive_expiry_empty_expiry_and_lru():
    async def run():
        clock, provider = Clock(), Provider()
        service = GeocodingService(replace(SETTINGS, cache_max_entries=2), provider, clock=clock)
        await service.search(CONTEXT, "First address")
        await service.search(CONTEXT, "First address")
        assert provider.calls == 1
        clock.now = 301
        await service.search(CONTEXT, "First address")
        assert provider.calls == 2
        for query in ("Second address", "Third address", "First address"):
            clock.now += 1
            await service.search(CONTEXT, query)
        assert provider.calls == 5
        provider.result = ()
        clock.now += 1
        assert not (await service.search(CONTEXT, "Missing address")).candidates
        clock.now += 29
        await service.search(CONTEXT, "Missing address")
        assert provider.calls == 6
        clock.now += 2
        await service.search(CONTEXT, "Missing address")
        assert provider.calls == 7
        await service.aclose()
        await service.aclose()
        assert provider.closed == 1
    asyncio.run(run())


def test_cache_partitions_context_language_limit_and_preserves_query_echo():
    async def run():
        clock, provider = Clock(), Provider()
        service = GeocodingService(SETTINGS, provider, clock=clock)
        await service.search(CONTEXT, "  Ｆixture   address  ")
        result = await service.search(CONTEXT, "Fixture address")
        assert provider.calls == 1 and result.query == "Fixture address"
        variants = [
            (replace(CONTEXT, data_pack="eu-nl-de-be-2024"), "en", 5),
            (replace(CONTEXT, graph_version="changed"), "en", 5),
            (replace(CONTEXT, coverage_version="changed"), "en", 5),
            (CONTEXT, "de", 5), (CONTEXT, "en", 1),
        ]
        for context, lang, limit in variants:
            clock.now += 1
            result = await service.search(context, "Fixture address", lang, limit)
            assert len(result.candidates) <= limit
        assert provider.calls == 6
        await service.aclose()
    asyncio.run(run())


def test_single_flight_caller_cancellation_and_global_limiter():
    async def run():
        clock, provider = Clock(), Provider()
        service = GeocodingService(SETTINGS, provider, clock=clock)
        first = asyncio.create_task(service.search(CONTEXT, "First address"))
        second = asyncio.create_task(service.search(CONTEXT, "First address"))
        await asyncio.sleep(0)
        first.cancel()
        with pytest.raises(asyncio.CancelledError):
            await first
        result = await second
        assert result.candidates and provider.calls == 1
        with pytest.raises(GeocodingRateLimited) as exc:
            await service.search(CONTEXT, "Other address")
        assert exc.value.code == "local_rate_limited" and provider.calls == 1
        await service.aclose()
        with pytest.raises(GeocodingUnavailable):
            await service.search(CONTEXT, "First address")
    asyncio.run(run())


@pytest.mark.parametrize("failure", [GeocodingBadResponse(), GeocodingTimeout(), GeocodingUnavailable(), GeocodingRateLimited(5, "provider")])
def test_failures_not_cached_and_provider_cooldown(failure):
    async def run():
        clock, provider = Clock(), Provider()
        service = GeocodingService(SETTINGS, provider, clock=clock)
        provider.failure = failure
        with pytest.raises(type(failure)):
            await service.search(CONTEXT, "First address")
        if isinstance(failure, GeocodingRateLimited):
            clock.now = 2
            with pytest.raises(GeocodingRateLimited):
                await service.search(CONTEXT, "Different address")
        clock.now = 61
        provider.failure = None
        assert (await service.search(CONTEXT, "First address")).candidates
        assert provider.calls == 2
        await service.aclose()
    asyncio.run(run())


def test_demo_catalog_matches_snapshot_and_never_calls_upstream():
    async def run():
        provider = Provider()
        service = GeocodingService(GeocodingSettings(), provider)
        context = GeocodingContext("dev-mini", "dev-mini-v1", "demo-v1", (-95.4, 29.75, -95.34, 29.77))
        result = await service.search(context, "Учебный терминал", "ru")
        with (ROOT / "data/sample/dev-mini/road_nodes.csv").open() as handle:
            nodes = {row['node_id']: row for row in csv.DictReader(handle)}
        assert len(result.candidates) == 2
        for candidate in result.candidates:
            node = nodes[candidate.source.object_id]
            assert (candidate.lat, candidate.lon) == (float(node['lat']), float(node['lon']))
            assert candidate.synthetic and candidate.coverage == "inside"
        assert not (await service.search(context, "unknown object")).candidates
        with pytest.raises(ValueError, match="mismatch"):
            await service.search(replace(context, graph_version="wrong"), "terminal a")
        with pytest.raises(GeocodingNotConfigured):
            await service.search(CONTEXT, "address")
        assert provider.calls == 0
        await service.aclose()
    asyncio.run(run())


@pytest.mark.parametrize("query,language,limit", [("ab", "en", 5), ("bad\nquery", "en", 5), ("x"*201, "en", 5), ("address", "xx", 5), ("address", "en", True), ("address", "en", 6)])
def test_invalid_search_never_calls_provider(query, language, limit):
    async def run():
        provider = Provider()
        service = GeocodingService(SETTINGS, provider)
        with pytest.raises(ValueError):
            await service.search(CONTEXT, query, language, limit)
        assert provider.calls == 0
        await service.aclose()
    asyncio.run(run())


def test_bbox_postfilter_is_not_routing_validation():
    async def run():
        provider = Provider()
        provider.result = (replace(provider.result[0], lat=0, lon=0),)
        service = GeocodingService(SETTINGS, provider)
        assert not (await service.search(CONTEXT, "address")).candidates
        await service.aclose()
    asyncio.run(run())


def test_transport_parameters_privacy_and_lifecycle(caplog):
    async def run():
        calls = []
        def handler(request):
            calls.append(request)
            return httpx2.Response(200, json=RAW)
        provider = PhotonProvider(SETTINGS, transport=httpx2.MockTransport(handler))
        result = await provider.search("Private fixture address", "de", 2, CONTEXT.bbox)
        assert len(result) == 2
        assert len(calls) == 1
        request = calls[0]
        assert request.url.path == "/api"
        assert request.url.params["bbox"] == "-95.377,29.748,-95.365,29.758"
        assert request.url.params["lang"] == "de" and request.url.params["limit"] == "2"
        assert request.headers["user-agent"] == SETTINGS.user_agent
        await provider.aclose()
        await provider.aclose()
        with pytest.raises(GeocodingUnavailable):
            await provider.search("address", "en", 5, CONTEXT.bbox)
    with caplog.at_level(logging.DEBUG):
        asyncio.run(run())
    assert "Private" not in caplog.text and "fixture+address" not in caplog.text
    assert "?q=" not in caplog.text


@pytest.mark.parametrize("status,content,headers,error", [
    (429, b"", {"Retry-After": "4"}, GeocodingRateLimited),
    (503, b"private internals", {}, GeocodingUnavailable),
    (302, b"", {"Location": "https://untrusted.example"}, GeocodingUnavailable),
    (200, b"broken json", {}, GeocodingBadResponse),
    (200, b" "*(MAX_BODY_BYTES+1), {}, GeocodingBadResponse),
    (200, b"{}", {"Content-Encoding": "br"}, GeocodingBadResponse),
], ids=["429", "503", "redirect", "malformed", "oversized", "encoded"])
def test_upstream_failures_never_become_empty_success(status, content, headers, error):
    async def run():
        calls = []
        def handler(request):
            calls.append(request)
            return httpx2.Response(status, content=content, headers=headers)
        provider = PhotonProvider(SETTINGS, transport=httpx2.MockTransport(handler))
        try:
            with pytest.raises(error) as exc:
                await provider.search("address", "en", 5, CONTEXT.bbox)
            assert "private" not in str(exc.value) and len(calls) == 1
        finally:
            await provider.aclose()
    asyncio.run(run())


@pytest.mark.parametrize("failure", [httpx2.ConnectError("private"), httpx2.ReadTimeout("private")])
def test_transport_exception_mapping(failure):
    async def run():
        def handler(request):
            raise failure
        provider = PhotonProvider(SETTINGS, transport=httpx2.MockTransport(handler))
        try:
            expected = GeocodingTimeout if isinstance(failure, httpx2.TimeoutException) else GeocodingUnavailable
            with pytest.raises(expected) as exc:
                await provider.search("address", "en", 5, CONTEXT.bbox)
            assert "private" not in str(exc.value)
        finally:
            await provider.aclose()
    asyncio.run(run())


def test_total_deadline_bounds_transport_and_closes_stream():
    async def run():
        closed = []
        class SlowStream(httpx2.AsyncByteStream):
            async def __aiter__(self):
                yield b'{"type":'
                await asyncio.sleep(10)
                yield b'"FeatureCollection","features":[]}'

            async def aclose(self):
                closed.append(True)
        provider = PhotonProvider(replace(SETTINGS, timeout_seconds=.02), transport=httpx2.MockTransport(
            lambda request: httpx2.Response(200, stream=SlowStream()),
        ))
        try:
            with pytest.raises(GeocodingTimeout):
                await provider.search("address", "en", 5, CONTEXT.bbox)
            assert closed == [True]
        finally:
            await provider.aclose()
    asyncio.run(run())


@pytest.mark.parametrize("header,expected", [(None, 2), ("broken", 2), ("-4", 2), ("0", 1), ("99999", 60), ("Wed, 21 Oct 2015 07:28:05 GMT", 5)])
def test_retry_after(header, expected):
    assert retry_after_seconds(header, 1445412480) == expected


def test_output_serialization_is_detached_from_api_models():
    assert asdict(normalize_photon(RAW)[0])["source"]["object_id"] == "N:9223372036854775807"


def test_service_deadline_and_shutdown_cancel_inflight_without_caching():
    async def run():
        cancelled = []
        class SlowProvider(Provider):
            async def search(self, *args):
                try:
                    await asyncio.sleep(10)
                finally:
                    cancelled.append(True)
        provider = SlowProvider()
        service = GeocodingService(replace(SETTINGS, timeout_seconds=.02), provider)
        with pytest.raises(GeocodingTimeout):
            await service.search(CONTEXT, "address")
        assert cancelled == [True]
        await service.aclose()
        service = GeocodingService(SETTINGS, provider)
        waiter = asyncio.create_task(service.search(CONTEXT, "address"))
        await asyncio.sleep(0)
        await asyncio.sleep(0)
        await service.aclose()
        with pytest.raises(asyncio.CancelledError):
            await waiter
        assert cancelled == [True, True] and provider.closed == 2
    asyncio.run(run())


def test_valid_empty_photon_response():
    async def run():
        provider = PhotonProvider(SETTINGS, transport=httpx2.MockTransport(
            lambda request: httpx2.Response(200, json={"type": "FeatureCollection", "features": []}),
        ))
        try:
            assert await provider.search("address", "en", 5, CONTEXT.bbox) == ()
        finally:
            await provider.aclose()
    asyncio.run(run())


def test_inflight_capacity_is_bounded_and_recovers_after_completion():
    async def run():
        started, release = asyncio.Event(), asyncio.Event()
        class WaitingProvider(Provider):
            async def search(self, *args):
                started.set()
                await release.wait()
                return self.result
        clock, provider = Clock(), WaitingProvider()
        service = GeocodingService(replace(SETTINGS, cache_max_entries=1), provider, clock=clock)
        first = asyncio.create_task(service.search(CONTEXT, "First address"))
        await started.wait()
        clock.now = 2
        with pytest.raises(GeocodingRateLimited):
            await service.search(CONTEXT, "Second address")
        release.set()
        await first
        assert (await service.search(CONTEXT, "Second address")).candidates
        await service.aclose()
    asyncio.run(run())

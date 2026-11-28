"""Road response transport and snapshot-cache regressions; no public services."""

import gzip
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from backend.app import road_responses, routing
from backend.app.road_responses import RoadResponses, accepts_gzip
from backend.app.schemas import RoadFeatureCollection
from backend.tests.w17_helpers import fixture_app, fixture_registry


@pytest.mark.parametrize(
    "header,expected",
    [
        ("", False),
        ("br", False),
        ("gzip", True),
        ("GZip", True),
        ("br, gzip;q=0.5", True),
        ("*;q=0.8", True),
        ("gzip;q=0, *;q=1", False),
        ("gzip;q=0.001", True),
        ("gzip;q=1.1", False),
        ("gzip;q=nan", False),
        ("gzip;q=0.5, identity;q=1", False),
        ("gzip;q=1, identity;q=0.5", True),
        ("gzip;q=0, gzip", False),
    ],
)
def test_gzip_negotiation_respects_quality_and_explicit_exclusion(header, expected):
    assert accepts_gzip(header) is expected


def test_gzip_is_lossless_and_each_cached_http_response_has_own_request_identity():
    registry = fixture_registry()
    expected = routing.road_feature_collection("dev-mini", registry=registry).model_dump(
        mode="json"
    )
    app = fixture_app(registry=registry)
    with (
        patch.object(
            road_responses, "road_feature_collection", wraps=routing.road_feature_collection
        ) as build,
        TestClient(app) as client,
    ):
        first = client.get(
            "/api/v1/roads?data_pack=dev-mini",
            headers={"Accept-Encoding": "gzip", "X-Request-ID": "first-road"},
        )
        second = client.get(
            "/api/v1/roads?data_pack=dev-mini",
            headers={"Accept-Encoding": "identity", "X-Request-ID": "second-road"},
        )
    assert first.status_code == second.status_code == 200
    assert first.json() == second.json() == expected
    RoadFeatureCollection.model_validate(first.json())
    assert first.headers["content-encoding"] == "gzip" and "content-encoding" not in second.headers
    assert int(first.headers["content-length"]) < int(second.headers["content-length"])
    assert (
        first.headers["x-request-id"] == "first-road"
        and second.headers["x-request-id"] == "second-road"
    )
    assert (
        first.headers["cache-control"] == "no-store" and "Accept-Encoding" in first.headers["vary"]
    )
    assert build.call_count == 1


def test_serialized_snapshot_is_reused_without_compressing_or_serializing_again():
    cache = RoadResponses(fixture_registry())
    with patch.object(
        road_responses, "road_feature_collection", wraps=routing.road_feature_collection
    ) as build:
        with ThreadPoolExecutor(max_workers=4) as workers:
            replies = list(workers.map(lambda _: cache.response("dev-mini", "gzip"), range(8)))
    assert build.call_count == 1
    assert all(reply.body is replies[0].body for reply in replies)
    assert len({id(reply) for reply in replies}) == 8
    assert gzip.decompress(replies[0].body) == cache.response("dev-mini").body


def test_replacing_snapshot_invalidates_cache_even_if_version_text_is_unchanged():
    registry = fixture_registry()
    cache = RoadResponses(registry)
    first = cache.response("dev-mini")
    entry = registry.entry_for("dev-mini")
    edge = entry.snapshot.edges[0].model_copy(update={"road_class": "new-class"})
    entry.snapshot = replace(entry.snapshot, edges=(edge, *entry.snapshot.edges[1:]))
    with patch.object(
        road_responses, "road_feature_collection", wraps=routing.road_feature_collection
    ) as build:
        second = cache.response("dev-mini")
    assert build.call_count == 1 and first.body != second.body
    assert cache.response("dev-mini").body is second.body


def test_http_cache_uses_current_app_registry_after_replacement():
    app = fixture_app()
    with TestClient(app) as client:
        first = client.get("/api/v1/roads?data_pack=dev-mini").json()
        replacement = fixture_registry()
        entry = replacement.entry_for("dev-mini")
        edge = entry.snapshot.edges[0].model_copy(update={"road_class": "replacement-class"})
        entry.snapshot = replace(entry.snapshot, edges=(edge, *entry.snapshot.edges[1:]))
        app.state.router_registry = replacement
        second = client.get("/api/v1/roads?data_pack=dev-mini").json()
    assert first["graph_version"] == second["graph_version"]
    assert first != second
    assert second["features"][0]["properties"]["road_class"] == "replacement-class"


@pytest.mark.parametrize("kwargs", [{"max_bytes": 1}, {"max_entries": 0}])
def test_oversized_or_disabled_cache_does_not_retain_payload(kwargs):
    cache = RoadResponses(fixture_registry(), **kwargs)
    with patch.object(
        road_responses, "road_feature_collection", wraps=routing.road_feature_collection
    ) as build:
        cache.response("dev-mini")
        cache.response("dev-mini")
    assert build.call_count == 2 and cache._bytes == 0


def test_lru_evicts_other_pack_and_total_byte_budget_is_enforced():
    registry = fixture_registry()
    snapshot = registry.entry_for("dev-mini").snapshot
    for pack in ("second", "third"):
        registry._entries[pack] = routing.RouterRegistryEntry(replace(snapshot, data_pack_id=pack))
    cache = RoadResponses(registry, max_entries=2)
    cache.response("dev-mini")
    cache.response("second")
    cache.response("dev-mini")
    cache.response("third")
    assert list(cache._entries) == ["dev-mini", "third"]
    assert cache._bytes == sum(e.size for e in cache._entries.values()) <= cache.max_bytes
    cache.max_bytes = cache._entries["dev-mini"].size + 10
    cache.response("second")
    assert len(cache._entries) <= 1 and cache._bytes <= cache.max_bytes


def test_warm_file_cache_never_masks_postgis_read_failure_or_invalid_source(monkeypatch):
    from pathlib import Path

    registry = routing.RouterRegistry.from_data_packs(
        {
            "osm-houston-downtown": Path(__file__).resolve().parents[2]
            / "data/sample/osm-houston-downtown/manifest.yaml"
        },
        preload_graphs=False,
    )
    app = fixture_app(registry=registry, policies={})
    monkeypatch.setenv("ROUTING_GEOMETRY_SOURCE", "file")
    with TestClient(app) as client:
        assert client.get("/api/v1/roads?data_pack=osm-houston-downtown").status_code == 200
        monkeypatch.setenv("ROUTING_GEOMETRY_SOURCE", "postgis")
        with (
            patch.object(routing, "_postgis_enabled", return_value=True),
            patch.object(routing.db, "road_features", return_value=[]) as read,
        ):
            rejected = client.get("/api/v1/roads?data_pack=osm-houston-downtown")
        assert read.call_count == 1 and rejected.status_code == 422
        assert rejected.json()["error"]["request_id"] == rejected.headers["x-request-id"]
        monkeypatch.setenv("ROUTING_GEOMETRY_SOURCE", "invalid")
        assert client.get("/api/v1/roads?data_pack=osm-houston-downtown").status_code == 422
        monkeypatch.setenv("ROUTING_GEOMETRY_SOURCE", "file")
        assert client.get("/api/v1/roads?data_pack=osm-houston-downtown").status_code == 200


def test_postgis_geometry_is_revalidated_every_time_and_errors_are_not_cached(monkeypatch):
    registry = fixture_registry()
    cache = RoadResponses(registry)
    monkeypatch.setattr(road_responses, "_uses_postgis", lambda _: True)
    with patch.object(
        road_responses, "road_feature_collection", wraps=routing.road_feature_collection
    ) as build:
        cache.response("dev-mini")
        cache.response("dev-mini")
    assert build.call_count == 2 and not cache._entries
    monkeypatch.setattr(
        road_responses,
        "road_feature_collection",
        lambda *args, **kwargs: (_ for _ in ()).throw(ValueError("invalid geometry")),
    )
    with pytest.raises(ValueError, match="invalid geometry"):
        cache.response("dev-mini")


def test_unknown_pack_retains_404_json_error():
    with TestClient(fixture_app()) as client:
        response = client.get(
            "/api/v1/roads?data_pack=unknown",
            headers={"Accept-Encoding": "gzip", "X-Request-ID": "unknown-road"},
        )
    assert response.status_code == 404
    assert (
        response.json()["error"]["request_id"] == response.headers["x-request-id"] == "unknown-road"
    )
    assert "content-encoding" not in response.headers

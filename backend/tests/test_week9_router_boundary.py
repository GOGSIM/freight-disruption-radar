"""Source-independent registry contract; native cases run in cpp-pybind CI."""
from __future__ import annotations

import importlib.util
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from backend.app import routing
from backend.app.main import create_app


@pytest.fixture
def manifest(tmp_path):
    (tmp_path / "manifest.yaml").write_text(
        "name: independent\nversion: 9\nnetwork_release_id: 72\ntype: synthetic\n"
        "graph_version: independent-a\nspatial_scope: global\ntemporal_scope: test\n"
        "sources:\n  - id: independent\n    upstream_version: v1\n", encoding="utf-8")
    (tmp_path / "road_nodes.csv").write_text(
        "node_id,lat,lon\n-1,51,5\n0,51.1,5.1\n7,51.2,5.2\n", encoding="utf-8")
    (tmp_path / "road_edges.csv").write_text(
        'edge_id,from_node,to_node,distance_m,fixture_risk,geometry\n'
        '-9223372036854775808,-1,0,10,0.1,"[[5,51],[5.1,51.1]]"\n'
        '9223372036854775807,0,7,20,0.2,"[[5.1,51.1],[5.2,51.2]]"\n', encoding="utf-8")
    return tmp_path / "manifest.yaml"


def test_empty_registry_and_wrong_pack_key(manifest):
    assert routing.RouterRegistry.from_data_packs({}).manifests == {}
    with pytest.raises(routing.UnknownDataPack):
        routing.RouterRegistry.from_data_packs({}).entry_for("dev-mini")
    with pytest.raises(ValueError, match="Registry key"):
        routing.RouterRegistry.from_data_packs({"wrong": manifest}, preload_graphs=False)


@pytest.mark.parametrize("preload", [False, True])
def test_absent_binding_preserves_read_only_startup(manifest, preload):
    with patch("backend.app.routing._build_router_graph", side_effect=routing.RouterBindingUnavailable):
        registry = routing.RouterRegistry.from_data_packs({"independent": manifest}, preload_graphs=preload)
        assert registry.entry_for("independent").graph is None
        with pytest.raises(routing.RouterBindingUnavailable):
            registry.shortest_path("independent", -1, 7)
        assert registry.entry_for("independent").graph is None


@pytest.mark.parametrize("metadata", [None, ("other", "independent-a", 72),
                                     ("independent", "wrong", 72),
                                     ("independent", "independent-a", 73)])
def test_invalid_native_identity_is_not_cached(manifest, metadata):
    graph = SimpleNamespace()
    if metadata is not None:
        graph = SimpleNamespace(**dict(zip(
            ("data_pack_id", "graph_version", "network_release_id"), metadata)))
    registry = routing.RouterRegistry.from_data_packs({"independent": manifest}, preload_graphs=False)
    with patch("importlib.import_module", return_value=SimpleNamespace(RouterGraph=lambda *a: graph)):
        with pytest.raises((ValueError, routing.RouterBindingUnavailable)):
            registry.shortest_path("independent", -1, 7)
    assert registry.entry_for("independent").graph is None


@pytest.mark.skipif(importlib.util.find_spec("freight_router_py") is None, reason="native module required")
@pytest.mark.parametrize("preload", [False, True])
@pytest.mark.parametrize("db_rows", [None, [{"id": "independent", "name": "Independent", "status": "planned"}]])
def test_new_pack_catalog_roads_and_native_rest(manifest, preload, db_rows):
    with (patch("backend.app.routing._uses_postgis", return_value=False),
          patch("backend.app.api.v1.router.try_database", return_value=db_rows)):
        app = create_app()
        registry = routing.RouterRegistry.from_data_packs({"independent": manifest}, preload_graphs=preload)
        app.state.router_registry = registry
        with TestClient(app) as client:
            rows = client.get("/api/v1/data-packs").json()
            assert next(r for r in rows if r["id"] == "independent")["status"] == "ready"
            roads = client.get("/api/v1/roads?data_pack=independent")
            assert roads.status_code == 200
            assert roads.json()["graph_version"] == "independent-a"
            payload = {"data_pack": "independent", "origin_node_id": "-1", "destination_node_id": "7"}
            response = client.post("/api/v1/routes/compare", json=payload)
            assert response.status_code == 200, response.text
            result = response.json()
            assert result["shortest"]["edge_ids"] == ["-9223372036854775808", "9223372036854775807"]
            assert result["shortest"]["distance_m"] == 30
            assert result["risk_version"] == "graph-base-risk-v1"
            assert result["safest"]["status"] == "unavailable"
            graph = registry.entry_for("independent").graph
            assert graph.graph_version == result["graph_version"]
            with pytest.raises(AttributeError):
                graph.graph_version = "mutated"
            zero = client.post("/api/v1/routes/compare", json={**payload, "destination_node_id": "-1"})
            assert zero.json()["shortest"]["geometry"] is None
            reverse = client.post("/api/v1/routes/compare", json={**payload, "origin_node_id": "7", "destination_node_id": "-1"})
            assert reverse.status_code == 404
            assert registry.entry_for("independent").graph is graph


@pytest.mark.skipif(importlib.util.find_spec("freight_router_py") is None, reason="native module required")
def test_native_owns_arrays_and_identity_across_versions():
    import gc

    import freight_router_py as native
    import numpy as np

    ids = np.array([-1, 0], dtype=np.int64)
    distance = np.array([10.0])
    def build(version):
        return native.RouterGraph("independent", version, 72, ids,
                                  [51.0, 51.1], [5.0, 5.1], [-7], [-1], [0], distance, [0.0])
    first, second = build("a"), build("b")
    ids[:] = [111, 222]
    distance[:] = [99.0]
    del ids, distance
    gc.collect()
    assert first.graph_version == "a" and second.graph_version == "b"
    assert first.shortest_path(-1, 0)["distance_m"] == 10
    assert second.astar_path(-1, 0)["distance_m"] == 10

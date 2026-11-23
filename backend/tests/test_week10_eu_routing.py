from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from etl.eu_routing import configured_manifest
from scripts.materialize_eu_graph import RELEASE, materialize

ROOT = Path(__file__).resolve().parents[2]
NATIVE = importlib.util.find_spec("freight_router_py") is not None


def configure_test_snap_policy(app):
    """Explicit native-test threshold, never an approved runtime EU default."""
    from backend.app.endpoint_policy import EndpointPolicy

    snapshot = app.state.router_registry.entry_for("eu-nl-de-be-2024").snapshot
    app.state.router_registry.endpoint_policies = {snapshot.data_pack_id: EndpointPolicy(
        data_pack=snapshot.data_pack_id, graph_version=snapshot.graph_version,
        network_release_id=str(snapshot.network_release_id), version="test-eu-snap-v1",
        bbox=(4.3,49.9,8.9,52.0), max_snap_distance_m=1000,
    )}


def test_optional_graph_and_corrupt_configuration_fail_explicitly(monkeypatch, tmp_path):
    monkeypatch.delenv("ROUTING_EU_GRAPH_MANIFEST", raising=False)
    assert configured_manifest() is None
    monkeypatch.setenv("ROUTING_EU_GRAPH_MANIFEST", str(tmp_path / "missing.yaml"))
    with pytest.raises(FileNotFoundError):
        configured_manifest()
    sample = ROOT / "data/sample/eu-osm-offline/manifest.yaml"
    monkeypatch.setenv("ROUTING_EU_GRAPH_MANIFEST", str(sample))
    assert configured_manifest() == sample.resolve()


def test_normalized_release_is_idempotent_and_rejects_modified_output(tmp_path):
    output = tmp_path / "graph"
    manifest = materialize(output)
    assert materialize(output) == manifest
    with (output / "road_nodes.csv").open("a", encoding="utf-8") as stream:
        stream.write("broken")
    with pytest.raises(ValueError, match="modified release"):
        materialize(output)


@pytest.mark.skipif(not NATIVE, reason="native module required")
def test_eu_offline_sample_runs_through_existing_rest(monkeypatch):
    monkeypatch.setenv(
        "ROUTING_EU_GRAPH_MANIFEST", str(ROOT / "data/sample/eu-osm-offline/manifest.yaml")
    )
    monkeypatch.setenv("ROUTING_GEOMETRY_SOURCE", "auto")
    monkeypatch.setenv("DATABASE_URL", "postgresql://unused/unrelated-database")
    from backend.app.main import create_app

    expected = json.loads(
        (ROOT / "data/sample/eu-osm-offline/expected-route.json").read_text(encoding="utf-8")
    )
    app = create_app()
    configure_test_snap_policy(app)
    with (
        patch(
            "backend.app.db.road_features", side_effect=AssertionError("EU file pack queried DB")
        ),
        patch(
            "backend.app.db.route_edge_geometries",
            side_effect=AssertionError("EU file pack queried DB"),
        ),
        TestClient(app) as client,
    ):
        roads = client.get("/api/v1/roads?data_pack=eu-nl-de-be-2024")
        assert roads.status_code == 200, roads.text
        assert len(roads.json()["features"]) == expected["edge_count"]
        result = client.post("/api/v1/routes/compare", json=expected["request"])
        assert result.status_code == 200, result.text
        assert result.json()["shortest"]["edge_ids"] == expected["edge_ids"]
        assert result.json()["shortest"]["distance_m"] == pytest.approx(expected["distance_m"])
        assert result.json()["graph_version"].startswith("eu-osm-sample-")


@pytest.mark.skipif(not NATIVE, reason="native module required")
def test_full_eu_release_six_routes_versions_and_risk_guard(monkeypatch, tmp_path):
    manifest = materialize(tmp_path / "eu-graph")
    monkeypatch.setenv("ROUTING_EU_GRAPH_MANIFEST", str(manifest))
    monkeypatch.setenv("ROUTING_GEOMETRY_SOURCE", "auto")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    from backend.app.main import create_app
    from scripts.verify_eu_routes import audit_restrictions, verify_path

    controls = json.loads((RELEASE / "control-routes.json").read_text(encoding="utf-8"))
    app = create_app()
    configure_test_snap_policy(app)
    with TestClient(app) as client:
        pack = next(
            row
            for row in client.get("/api/v1/data-packs").json()
            if row["id"] == controls["data_pack"]
        )
        assert pack["status"] == "ready" and pack["graph_version"] == controls["graph_version"]
        entry = client.app.state.router_registry.entry_for(pack["id"])
        assert entry.snapshot.node_count == controls["node_count"]
        assert entry.snapshot.edge_count == controls["edge_count"]
        relations = json.loads(manifest.with_name("restrictions.json").read_text(encoding="utf-8"))
        states = json.loads(manifest.with_name("turn-states.json").read_text(encoding="utf-8"))
        edges = {edge.edge_id: edge for edge in entry.snapshot.edges}
        for origin_name, origin in controls["endpoints"].items():
            for destination_name, destination in controls["endpoints"].items():
                source = int(origin["node_id"])
                targets = tuple(int(n) for n in destination["target_node_ids"])
                request = {
                    "data_pack": pack["id"],
                    "origin": dict(zip(("lat", "lon"), origin["requested_lat_lon"], strict=True)),
                    "destination": dict(
                        zip(("lat", "lon"), destination["requested_lat_lon"], strict=True)
                    ),
                }
                response = client.post("/api/v1/routes/compare", json=request)
                assert response.status_code == 200, response.text
                result = response.json()
                assert result["safest"]["status"] == "unavailable"
                assert result["risk_version"] == "eu-risk-unavailable-v1"
                dijkstra = entry.graph.shortest_path_to_any(source, targets)
                if origin_name != destination_name:
                    frozen = next(
                        p
                        for p in controls["expected_distances_m"]
                        if p["origin"] == origin_name and p["destination"] == destination_name
                    )
                    assert dijkstra["distance_m"] == pytest.approx(frozen["distance_m"])
                astar = entry.graph.astar_path_to_any(source, targets)
                assert astar["distance_m"] == pytest.approx(dijkstra["distance_m"])
                verify_path(dijkstra, entry.snapshot, source, targets)
                assert not audit_restrictions(dijkstra, edges, relations, states)
                if origin_name == destination_name:
                    assert result["shortest"]["geometry"] is None
        risk = client.post(
            "/api/v1/routes/compare",
            json={
                **request,
                "risk_context": {
                    "hazard_id": "eu-hazard",
                    "impact_version": "none",
                    "risk_lambda": 2,
                },
            },
        )
        assert risk.status_code == 503
        bad = client.post(
            "/api/v1/routes/compare",
            json={
                "data_pack": pack["id"],
                "origin_node_id": "0",
                "destination": request["destination"],
            },
        )
        assert bad.status_code == 422
        # This approximate city point snaps to another component of the retained
        # major-road POC. A coordinate request must not silently choose a farther state.
        disconnected = client.post(
            "/api/v1/routes/compare",
            json={
                "data_pack": pack["id"],
                "origin": {"lat": 50.128, "lon": 8.596},
                "destination": {"lat": 51.94, "lon": 4.435},
            },
        )
        assert disconnected.status_code == 404
